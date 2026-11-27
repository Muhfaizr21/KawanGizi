package services

import (
	"backend/models"
	"backend/repositories"
	"bytes"
	"context"
	"crypto/md5"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"math"
	"mime/multipart"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

var (
	// ErrAIUnavailable dipakai controller untuk membalas 502.
	ErrAIUnavailable = errors.New("layanan AI tidak tersedia")
	// ErrImageRequired dipakai controller untuk membalas 400.
	ErrImageRequired = errors.New("file gambar wajib diunggah")
)

const (
	// Ambang suhu pengukuran yang dimasukkan petugas.
	minReleaseTempC = 75.0
	minHoldingTempC = 60.0

	maxImageBytes          = 8 << 20 // 8 MB
	minFreshnessConfidence = 0.70
	minMenuConfidence      = 0.50

	// defaultAITimeout memberi ruang bagi model YOLO yang lambat; dulu 30 detik
	// sementara server HTTP memutus koneksi di detik ke-10, jadi pengguna tidak
	// pernah melihat hasil, hanya "network error".
	defaultAITimeout = 60 * time.Second
	// defaultAIHealthTimeout untuk probe /health dari health check.
	defaultAIHealthTimeout = 3 * time.Second
	// defaultAIRetryAttempts = 1 percobaan tambahan, dipakai hanya untuk kegagalan
	// sementara (koneksi putus / 5xx) yang sering terjadi saat service AI bangun
	// dari cold start.
	defaultAIRetryAttempts = 2
	defaultAIRetryDelay    = 500 * time.Millisecond
)

// qrTokenPattern: token QR boks berformat MBG-... (mis. MBG-2026-SPPG01-SDN01P-B17).
var qrTokenPattern = regexp.MustCompile(`^MBG-[A-Za-z0-9-]+$`)

// wib adalah zona waktu Indonesia Barat untuk tampilan scannedAt.
var wib = time.FixedZone("WIB", 7*3600)

// CompartmentPrediction is one tray compartment returned by POST /predict-tray.
// BBoxNorm holds normalised coordinates (0-1) relative to the normalised tray.
type CompartmentPrediction struct {
	Index         int         `json:"index"`
	Row           int         `json:"row"`
	Col           int         `json:"col"`
	Cell          string      `json:"cell"`
	BBoxNorm      []float64   `json:"bbox_norm"`
	BBoxQuadNorm  [][]float64 `json:"bbox_quad_norm"`
	Empty         bool        `json:"empty"`
	FoodRatio     float64     `json:"food_ratio"`
	Texture       float64     `json:"texture"`
	MenuClassID   int         `json:"menu_class_id"`
	MenuClassName string      `json:"menu_class_name"`
	// MenuDisplayName adalah nama tampilan bahasa Indonesia dari layanan AI.
	// Kosong pada layanan AI lawas; caller menjatuhkannya ke menuDisplayName.
	MenuDisplayName string  `json:"menu_display_name"`
	MenuConfidence  float64 `json:"menu_confidence"`
	// DetectedCategory adalah kategori umum dari model deteksi objek
	// (mis. lauk, sayur, makanan_pokok). Kosong pada layanan AI lawas.
	DetectedCategory    string             `json:"detected_category"`
	DetectionConfidence float64            `json:"detection_confidence"`
	Mixed               bool               `json:"mixed"`
	Alternatives        map[string]float64 `json:"alternatives"`
	// Nutrition dan Spoilage dilampirkan layanan AI dari dataset 42 kelas.
	Nutrition *models.NutritionInfo `json:"nutrition"`
	Spoilage  *models.SpoilageInfo  `json:"spoilage"`
	// Kesegaran visual khusus buah/sayur dari checkpoint kesegaranbuah.pt.
	FreshnessClassName   string  `json:"freshness_class_name"`
	FreshnessDisplayName string  `json:"freshness_display_name"`
	FreshnessConfidence  float64 `json:"freshness_confidence"`
}

// Prediction is the JSON contract of POST {AI_BACKEND_URL}/predict-tray
// (dan POST /predict untuk layanan AI lawas yang belum mendukung sekat).
type Prediction struct {
	MenuClassName string `json:"menu_class_name"`
	MenuClassID   int    `json:"menu_class_id"`
	// MenuDisplayName dan FreshnessDisplayName adalah nama tampilan bahasa
	// Indonesia. Label mentah di atas tetap dipakai pencocokan (componentAliases).
	MenuDisplayName        string                  `json:"menu_display_name"`
	MenuConfidence         float64                 `json:"menu_confidence"`
	FreshnessClassName     string                  `json:"freshness_class_name"`
	FreshnessClassID       int                     `json:"freshness_class_id"`
	FreshnessDisplayName   string                  `json:"freshness_display_name"`
	FreshnessConfidence    float64                 `json:"freshness_confidence"`
	FreshnessProbabilities map[string]float64      `json:"freshness_class_probabilities"`
	TrayDetected           *bool                   `json:"tray_detected"`
	Compartments           []CompartmentPrediction `json:"compartments"`
	Nutrition              *models.NutritionInfo   `json:"nutrition"`
	Spoilage               *models.SpoilageInfo    `json:"spoilage"`
	LatencyMS              float64                 `json:"latency_ms"`
}

// ScanSubmission adalah input tervalidasi untuk satu pemindaian boks.
//
// Dipakai struct (bukan daftar parameter) karenaSubmitScan sudah punya banyak
// input opsional; satu perubahan field tidak boleh menggeser posisi argumen.
type ScanSubmission struct {
	ActorID      string
	Image        []byte
	FileName     string
	QRToken      string
	BoxID        string
	BatchID      string
	Items        string
	HoldingTempC *float64
	ReleaseTempC *float64

	// DurationMS adalah lama inspeksi visual yang diukur klien, dalam
	// milidetik. Dipakai audit superadmin untuk menandai pindai "kilat"
	// (Juknis MBG Pasal 14). Nil bila klien tidak mengirimkannya.
	DurationMS *int

	Persist  bool
	Rating   int
	Feedback string

	// Mode analisis yang diminta pengguna ("kelayakan" atau "nutrisi"). Kosong
	// diperlakukan sebagai kelayakan supaya klien lama tetap berfungsi.
	Mode string
}

// ScanService defines business logic for the scan endpoint.
type ScanService interface {
	Predict(ctx context.Context, image []byte, fileName string) (*Prediction, error)
	SubmitScan(ctx context.Context, in ScanSubmission) (*models.ScanResult, error)
	ListRecent(ctx context.Context, actorID string, limit int) ([]models.ScanLog, error)
	UpdateFeedback(ctx context.Context, id string, rating int, feedback string, tempC *float64) error
	DeleteScan(ctx context.Context, actorID, id string) error
	DeleteAllScans(ctx context.Context, actorID string) error
	// CheckAIHealth memprobe layanan AI tanpa mengirim gambar, untuk health check.
	CheckAIHealth(ctx context.Context) models.AIDependencyStatus
}

type scanService struct {
	repo         repositories.ScanRepository
	aiURL        string
	nutrition    NutritionService
	client       *http.Client
	healthClient *http.Client
	// retryAttempts dan retryDelay mengatur percobaan ulang saat layanan AI
	// kelihatan hidup tapi sedang sibuk atau belum siap.
	retryAttempts int
	retryDelay    time.Duration
}

// ScanOption menyesuaikan scanService tanpa mengubah NewScanService yang dipakai
// banyak call site dan test.
type ScanOption func(*scanService)

// WithAITimeout menimpa batas waktu satu panggilan ke layanan AI.
func WithAITimeout(d time.Duration) ScanOption {
	return func(s *scanService) {
		if d > 0 {
			s.client.Timeout = d
		}
	}
}

// WithAIHealthTimeout menimpa batas waktu probe /health.
func WithAIHealthTimeout(d time.Duration) ScanOption {
	return func(s *scanService) {
		if d > 0 {
			s.healthClient.Timeout = d
		}
	}
}

// WithAIRetry mengatur jumlah percobaan dan jeda antar percobaan saat layanan AI
// gagal karena masalah sementara.
func WithAIRetry(attempts int, delay time.Duration) ScanOption {
	return func(s *scanService) {
		if attempts > 0 {
			s.retryAttempts = attempts
		}
		if delay > 0 {
			s.retryDelay = delay
		}
	}
}

// NewScanService injects the repository, AI service URL, and nutrition service (Dependency Injection).
func NewScanService(repo repositories.ScanRepository, aiURL string, nutrition NutritionService, opts ...ScanOption) ScanService {
	service := &scanService{
		repo:          repo,
		aiURL:         strings.TrimRight(strings.TrimSpace(aiURL), "/"),
		nutrition:     nutrition,
		client:        &http.Client{Timeout: defaultAITimeout},
		healthClient:  &http.Client{Timeout: defaultAIHealthTimeout},
		retryAttempts: defaultAIRetryAttempts,
		retryDelay:    defaultAIRetryDelay,
	}
	for _, opt := range opts {
		opt(service)
	}
	return service
}

// Predict forwards the image to the Python AI service (multipart field "image").
// Endpoint /predict-tray diprioritaskan agar tiap sekat nampan diprediksi
// terpisah; layanan AI lawas yang hanya mengenal /predict tetap didukung.
func (s *scanService) Predict(ctx context.Context, image []byte, fileName string) (*Prediction, error) {
	if len(image) == 0 {
		return nil, ErrImageRequired
	}
	if len(image) > maxImageBytes {
		return nil, fmt.Errorf("%w: ukuran gambar maksimal %d byte", ErrImageRequired, maxImageBytes)
	}

	pred, status, err := s.postPrediction(ctx, "/predict-tray", image, fileName)
	if status == http.StatusNotFound || status == http.StatusMethodNotAllowed {
		pred, status, err = s.postPrediction(ctx, "/predict", image, fileName)
	}
	if err != nil {
		return nil, err
	}
	if status != http.StatusOK {
		return nil, fmt.Errorf("AI service membalas HTTP %d (pastikan AI_BACKEND_URL=%s menunjuk ke layanan AI yang hidup)", status, s.aiURL)
	}
	return pred, nil
}

// postPrediction mengirim satu foto ke endpoint AI dan membalas status HTTP-nya.
// Kesalahan sementara (koneksi putus, 429, 5xx) dicoba ulang sebentar karena
// layanan AI di platform ter-hosting sering butuh waktu untuk bangun dari cold start.
func (s *scanService) postPrediction(ctx context.Context, path string, image []byte, fileName string) (*Prediction, int, error) {
	var (
		pred   *Prediction
		status int
		err    error
	)
	for attempt := 0; attempt < s.retryAttempts; attempt++ {
		pred, status, err = s.doPrediction(ctx, path, image, fileName)
		if !isTransientAIError(status, err) {
			return pred, status, err
		}
		if attempt == s.retryAttempts-1 {
			break
		}
		log.Printf("Peringatan: layanan AI gagal sementara (status=%d err=%v), mencoba ulang %d/%d", status, err, attempt+1, s.retryAttempts-1)
		if !sleepCtx(ctx, s.retryDelay) {
			return pred, status, err
		}
	}
	return pred, status, err
}

// isTransientAIError menandai kegagalan yang layak dicoba ulang: layanan tidak
// menjawab (koneksi refused/timeout) atau sedang menumpuk antrean (429/5xx).
// 4xx lain berarti permintaan atau konfigurasi yang salah dan tidak akan berubah
// dengan dicoba ulang.
func isTransientAIError(status int, err error) bool {
	if err != nil {
		return true
	}
	return status == http.StatusTooManyRequests || status >= http.StatusInternalServerError
}

// sleepCtx menunda sebentar tanpa meninggalkan context, sehingga permintaan yang
// sudah dibatalkan klien tidak tetap hidup selama masa tunggu.
func sleepCtx(ctx context.Context, d time.Duration) bool {
	if d <= 0 {
		return true
	}
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return false
	case <-timer.C:
		return true
	}
}

// doPrediction melakukan satu percobaan HTTP tanpa logika retry.
func (s *scanService) doPrediction(ctx context.Context, path string, image []byte, fileName string) (*Prediction, int, error) {
	var body bytes.Buffer
	writer := multipart.NewWriter(&body)
	part, err := writer.CreateFormFile("image", fileName)
	if err != nil {
		return nil, 0, fmt.Errorf("menyiapkan multipart: %w", err)
	}
	if _, err := part.Write(image); err != nil {
		return nil, 0, fmt.Errorf("menulis gambar: %w", err)
	}
	if err := writer.Close(); err != nil {
		return nil, 0, fmt.Errorf("menutup multipart: %w", err)
	}

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, s.aiURL+path, &body)
	if err != nil {
		return nil, 0, fmt.Errorf("membuat request AI: %w", err)
	}
	req.Header.Set("Content-Type", writer.FormDataContentType())

	resp, err := s.client.Do(req)
	if err != nil {
		if s.aiURL == "" {
			return nil, 0, fmt.Errorf("AI_BACKEND_URL belum diisi, layanan AI tidak bisa dihubungi: %w", err)
		}
		return nil, 0, fmt.Errorf("memanggil AI service di %s: %w", s.aiURL, err)
	}
	defer resp.Body.Close()

	raw, err := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if err != nil {
		return nil, resp.StatusCode, fmt.Errorf("membaca respons AI: %w", err)
	}
	if resp.StatusCode != http.StatusOK {
		return nil, resp.StatusCode, nil
	}

	pred := &Prediction{}
	if err := json.Unmarshal(raw, pred); err != nil {
		return nil, resp.StatusCode, fmt.Errorf("respons AI tidak valid: %w", err)
	}
	return pred, http.StatusOK, nil
}

// CheckAIHealth memprobe GET {AI_BACKEND_URL}/health tanpa mengirim gambar.
// Nilai balik aman dipakai walau layanan AI mati total: pemanggil hanya perlu
// tahu apakah pemindaian akan berhasil atau berakhir 502.
func (s *scanService) CheckAIHealth(ctx context.Context) models.AIDependencyStatus {
	status := models.AIDependencyStatus{URL: s.aiURL}
	if s.aiURL == "" {
		status.Detail = "AI_BACKEND_URL belum diisi"
		return status
	}

	req, err := http.NewRequestWithContext(ctx, http.MethodGet, s.aiURL+"/health", nil)
	if err != nil {
		status.Detail = fmt.Sprintf("gagal menyusun request: %v", err)
		return status
	}

	start := time.Now()
	resp, err := s.healthClient.Do(req)
	status.LatencyMS = time.Since(start).Milliseconds()
	if err != nil {
		status.Detail = fmt.Sprintf("tidak dapat menghubungi layanan AI: %v", err)
		return status
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		status.Detail = fmt.Sprintf("layanan AI membalas HTTP %d", resp.StatusCode)
		return status
	}

	// Bentuk respons minimal; field lain di /health sengaja diabaikan.
	var payload struct {
		Status      string `json:"status"`
		ModelLoaded *bool  `json:"model_loaded"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<18)).Decode(&payload); err != nil {
		status.Detail = fmt.Sprintf("respons /health tidak valid: %v", err)
		return status
	}

	status.Reachable = true
	status.ModelsReady = payload.ModelLoaded != nil && *payload.ModelLoaded
	if !status.ModelsReady {
		status.Detail = "layanan AI hidup tetapi model belum termuat"
	}
	return status
}

// SubmitScan runs the two-stage verification (QR + visual AI), persists scan_logs,
// enriches the decision card with macros from the nutrition dataset, and returns it.
func (s *scanService) SubmitScan(ctx context.Context, in ScanSubmission) (*models.ScanResult, error) {
	actorID := in.ActorID
	image := in.Image
	fileName := in.FileName
	qrToken := strings.TrimSpace(in.QRToken)
	boxID := strings.TrimSpace(in.BoxID)
	batchID := strings.TrimSpace(in.BatchID)
	holdingTempC := in.HoldingTempC
	releaseTempC := in.ReleaseTempC
	durationMS := in.DurationMS
	rating := in.Rating
	feedback := in.Feedback
	if len(image) == 0 {
		return nil, ErrImageRequired
	}
	if fileName == "" {
		fileName = "capture.jpg"
	}

	// Normalisasi mode lebih dulu: menentukan bentuk laporan keluaran, jadi harus
	// settle sebelum cache dedup dan sebelum pemanggilan AI.
	mode := strings.ToLower(strings.TrimSpace(in.Mode))
	if mode == "" {
		mode = models.ScanModeKelayakan
	}

	// Hash isi foto. Dipakai untuk menolak submit ganda atas foto yang sama,
	// baik lewat cache memori (double-klik cepat) maupun lewat database
	// (retry jaringan, klik ulang tombol, atau backend yang sempat restart).
	imageHash := fmt.Sprintf("%x", md5.Sum(image))

	// Penjaga pertama: cache memori, menutup request identik yang datang
	// dalam hitungan detik.
	dedupKey := fmt.Sprintf("%s:%s:%s", actorID, mode, imageHash)
	if cached := getCachedScan(dedupKey); cached != nil {
		return cached, nil
	}

	// Penjaga kedua, bertahan lintas restart karena dicek di database. Kalau
	// foto yang sama baru saja tersimpan, hasil pindai tetap dikembalikan ke
	// pengguna, tapi baris riwayatnya tidak dibuat lagi supaya tidak kembar.
	var duplicateOf *models.ScanLog
	if in.Persist {
		dup, err := s.repo.FindRecentScanByImage(ctx, actorID, imageHash, duplicateScanWindow)
		if err != nil && !errors.Is(err, repositories.ErrNotFound) {
			// Penjaga bonus: kalau pengecekan gagal, scan tetap diproses normal.
			log.Printf("Peringatan: pengecekan duplikat scan gagal: %v", err)
		}
		if dup != nil {
			duplicateOf = dup
		}
	}

	pred, err := s.Predict(ctx, image, fileName)
	if err != nil {
		return nil, fmt.Errorf("%w: %v", ErrAIUnavailable, err)
	}

	freshClass := strings.TrimSpace(pred.FreshnessClassName)
	freshConfidence := clampConfidence(pred.FreshnessConfidence)
	menuClass := strings.TrimSpace(pred.MenuClassName)
	menuConfidence := clampConfidence(pred.MenuConfidence)
	if isInvalidMenuClass(menuClass) || menuConfidence < minMenuConfidence {
		menuClass = ""
	}
	// Nama tampilan bahasa Indonesia. Mengikuti menuClass yang sudah dibersihkan
	// sehingga prediksi di bawah ambang tidak ikut menampilkan namanya.
	menuDisplay := displayMenuName(pred.MenuDisplayName, menuClass)
	if menuClass == "" {
		menuDisplay = ""
	}
	freshDisplay := displayMenuName(pred.FreshnessDisplayName, freshClass)
	freshProbability := probabilityForClass(pred.FreshnessProbabilities, "fresh", "segar")
	score := math.Round(freshProbability*1000) / 10
	qrValid := qrTokenPattern.MatchString(qrToken)
	freshIsFresh := isFreshClass(freshClass)
	freshIsSpoiled := isSpoiledClass(freshClass)
	freshConfident := freshConfidence >= minFreshnessConfidence && (freshIsFresh || freshIsSpoiled)
	menuUsable := menuClass != "" && menuConfidence >= minMenuConfidence

	var reasons []string
	checks := []models.ScanCheck{}
	var batchNutrition []models.NutritionMatch
	var batchNutritionNote string
	lookupID := strings.TrimSpace(batchID)
	if lookupID == "" {
		lookupID = qrToken
	}
	var batchInfo *models.ScanBatchInfo
	if lookupID != "" {
		batchInfo, err = s.repo.FindBatch(ctx, lookupID)
		if err != nil {
			batchInfo = nil
			reasons = append(reasons, "data batch tidak dapat dibaca dari database")
		}
	}
	if batchInfo != nil {
		batchID = batchInfo.BatchID
		batchInfo.Note = "Data SPPG, menu, dan tanggal berasal dari batch produksi."
		batchIngredients := resolveBatchIngredients(batchInfo)
		batchInfo.Ingredients = make([]models.BatchIngredient, 0, len(batchIngredients))
		for _, item := range batchIngredients {
			batchInfo.Ingredients = append(batchInfo.Ingredients, models.BatchIngredient{Name: item.Name, WeightG: item.WeightG})
		}
		if s.nutrition != nil && len(batchIngredients) > 0 {
			matches, macros, nutritionNote, nutritionErr := s.nutrition.MatchItems(ctx, batchIngredients)
			if nutritionErr == nil && macros != nil && len(matches) == len(batchIngredients) {
				batchInfo.Macros = macros
				batchNutrition = matches
				batchNutritionNote = nutritionNote
				batchInfo.Note += " Gizi dihitung dari takaran resep dan dataset nutrisi."
			} else if nutritionErr != nil {
				batchInfo.Note += " Detail gizi resep belum dapat dihitung."
			} else {
				batchNutritionNote = nutritionNote
				if batchInfo.Macros != nil {
					batchInfo.Note += " Takaran resep belum lengkap di dataset; total memakai paket menu."
					batchNutritionNote = "Total gizi berasal dari paket menu; rincian beberapa bahan resep belum cocok dengan dataset."
				} else {
					batchInfo.Note += " Takaran resep belum cocok dengan dataset gizi; total belum tersedia."
				}
			}
		} else if batchInfo.Macros != nil {
			batchInfo.Note += " Gizi memakai total paket menu; rincian takaran resep belum tercatat."
			batchNutritionNote = "Makronutrien berasal dari nilai total paket menu di database."
		} else {
			batchInfo.Note += " Data gizi resep belum tercatat."
		}
	} else if lookupID != "" {
		batchInfo = &models.ScanBatchInfo{BatchID: lookupID, Note: "Batch/QR tidak ditemukan; data produksi dan resep belum tercatat."}
	}

	// 1. Verifikasi QR (Tahap 1) — hanya dijalankan bila token disertai.
	// Pemindaian foto makanan (tanpa boks) tidak menyertakan QR, sehingga
	// keputusan diambil dari hasil AI + suhu saja (konsisten dengan cek suhu opsional).
	if qrToken != "" {
		qrNote := "Format token " + qrToken + " diterima; keaslian dan rute belum diverifikasi"
		if !qrValid {
			qrNote = "Token " + qrToken + " tidak cocok format MBG-..."
		} else {
			reasons = append(reasons, "Token hanya diperiksa formatnya; tanda tangan digital, status batch, dan rute belum diverifikasi")
		}
		if batchInfo != nil && batchInfo.BatchID != "" && batchInfo.BatchID != lookupID {
			qrNote = "Token QR terhubung ke batch " + batchInfo.BatchID + "; tanda tangan digital dan rute belum diverifikasi"
		}
		checks = append(checks, models.ScanCheck{Label: "Verifikasi token QR boks", OK: qrValid, Note: qrNote})
		if !qrValid {
			reasons = append(reasons, "QR boks gagal verifikasi")
		}
	}

	// 2. Suhu lepas dapur (opsional).
	if in.ReleaseTempC != nil {
		ok := *in.ReleaseTempC >= minReleaseTempC
		note := fmt.Sprintf("%.1f°C — di atas ambang %.0f°C", *in.ReleaseTempC, minReleaseTempC)
		if !ok {
			note = fmt.Sprintf("%.1f°C — di bawah ambang %.0f°C", *in.ReleaseTempC, minReleaseTempC)
			reasons = append(reasons, fmt.Sprintf("suhu lepas dapur %.1f°C di bawah %.0f°C", *in.ReleaseTempC, minReleaseTempC))
		}
		checks = append(checks, models.ScanCheck{Label: "Suhu masak inti saat lepas dapur", OK: ok, Note: note})
	}

	// 3. Suhu holding (opsional).
	if in.HoldingTempC != nil {
		ok := *in.HoldingTempC >= minHoldingTempC
		note := fmt.Sprintf("%.1f°C — di atas ambang %.0f°C", *in.HoldingTempC, minHoldingTempC)
		if !ok {
			note = fmt.Sprintf("%.1f°C — di bawah ambang %.0f°C", *in.HoldingTempC, minHoldingTempC)
			reasons = append(reasons, fmt.Sprintf("suhu holding %.1f°C di bawah %.0f°C", *in.HoldingTempC, minHoldingTempC))
		}
		checks = append(checks, models.ScanCheck{Label: "Suhu holding boks", OK: ok, Note: note})
	}

	// 4. Pengenalan menu dan kesegaran hidangan matang dijalankan oleh model terpisah.
	menuNote := "Menu belum dikenali dengan keyakinan memadai"
	if menuUsable {
		menuNote = fmt.Sprintf("%s · keyakinan %.0f%%", menuDisplay, menuConfidence*100)
	}
	checks = append(checks, models.ScanCheck{Label: "Pengenalan menu (YOLOv8)", OK: menuUsable, Note: menuNote})
	if !menuUsable {
		reasons = append(reasons, "nama menu dari foto belum dapat dipastikan")
	}

	// 4b. Pencocokan komponen menu terhadap tiap sekat nampan.
	expectedMenu := expectedComponents(batchInfo)
	compartments := matchCompartments(pred.Compartments, expectedMenu)
	if len(compartments) > 0 {
		matchOK, matchNote := summarizeCompartments(compartments, expectedMenu)
		if pred.TrayDetected != nil && !*pred.TrayDetected {
			matchNote += "; nampan tidak terdeteksi, sekat memakai grid baku"
			reasons = append(reasons, "posisi nampan belum terdeteksi, pembagian sekat memakai pola baku")
		}
		checks = append(checks, models.ScanCheck{
			Label: fmt.Sprintf("Pencocokan komponen menu per sekat (%d sekat)", len(compartments)),
			OK:    matchOK,
			Note:  matchNote,
		})
		if !matchOK {
			reasons = append(reasons, "pencocokan komponen menu per sekat belum tuntas")
		}
	}

	// 4c. Informasi penyimpanan & pembusukan per kelas dari dataset 42 kelas.
	spoilageItems := collectSpoilage(compartments)
	spoilageNote := summarizeSpoilage(spoilageItems)
	if len(spoilageItems) > 0 {
		checks = append(checks, models.ScanCheck{
			Label: "Informasi penyimpanan & pembusukan",
			OK:    true,
			Note:  spoilageNote,
		})
	}

	freshNote := fmt.Sprintf("%s · keyakinan %.0f%%", freshDisplay, freshConfidence*100)
	if !freshConfident {
		freshNote += " · keyakinan rendah, perlu pemeriksaan petugas"
	} else if freshIsFresh {
		freshNote += " · prediksi visual, bukan penetapan keamanan pangan"
	} else {
		freshNote += " · hidangan ditahan untuk pemeriksaan petugas"
	}
	checks = append(checks, models.ScanCheck{Label: "Kesegaran hidangan matang (YOLOv8)", OK: freshConfident && freshIsFresh, Note: freshNote})
	if !freshConfident {
		reasons = append(reasons, "hasil kesegaran belum meyakinkan; perlu verifikasi petugas")
	} else if freshIsSpoiled {
		reasons = append(reasons, "AI mendeteksi hidangan tidak segar")
	}

	// Prediksi segar tidak membuktikan keamanan pangan; hasil tetap menunggu petugas.
	blocked := (qrToken != "" && !qrValid) || (freshConfident && freshIsSpoiled) ||
		(in.ReleaseTempC != nil && *in.ReleaseTempC < minReleaseTempC) ||
		(in.HoldingTempC != nil && *in.HoldingTempC < minHoldingTempC)

	var verdict, verdictLabel string
	switch {
	case blocked:
		verdict, verdictLabel = models.VerdictTolak, "DITAHAN UNTUK PEMERIKSAAN"
	default:
		verdict, verdictLabel = models.VerdictPeringatan, "PERLU VERIFIKASI PETUGAS"
	}
	note := strings.Join(reasons, "; ")
	visualSafetyNote := "Prediksi visual bukan penetapan keamanan pangan; validator tetap perlu memeriksa hidangan sesuai SOP."
	if note == "" {
		note = visualSafetyNote
	} else {
		note += "; " + visualSafetyNote
	}
	menuName := menuDisplay
	if batchInfo != nil && batchInfo.MenuName != "" {
		menuName = batchInfo.MenuName
	}

	// Identitas boks: dari client, atau diturunkan dari token QR.
	if boxID == "" && qrToken != "" {
		segments := strings.Split(qrToken, "-")
		boxID = "BOK-" + segments[len(segments)-1]
	}
	if boxID == "" {
		boxID = "BOK-TANPA-QR"
	}

	now := time.Now().In(wib)
	scanID := "TEMP-PREVIEW"
	savedFileName := ""
	// Foto yang sama sudah punya baris riwayat -> pakai kembali id & nama file
	// lamanya, jangan buat duplikat.
	alreadyStored := duplicateOf != nil

	if in.Persist && alreadyStored {
		scanID = duplicateOf.ID
		savedFileName = duplicateOf.ImageRef
	}

	if in.Persist && !alreadyStored {
		var err error
		scanID, err = s.nextScanID(ctx)
		if err != nil {
			return nil, fmt.Errorf("membuat id scan: %w", err)
		}

		// Simpan gambar ke folder uploads/
		savedFileName = scanID + ".webp"
		if err := saveUploadedImage(image, savedFileName); err != nil {
			// Tidak fatal — lanjutkan meski gagal simpan file
			savedFileName = fileName
		}
		// Upload gambar adalah artefak runtime privat, bukan bagian source code.
		// Abaikan foldernya agar foto pengguna tidak masuk ke perubahan Git.
		_ = os.WriteFile(filepath.Join("uploads", ".gitignore"), []byte("*\n!.gitignore\n"), 0644)
	}

	// Baris riwayat disiapkan di sini tapi baru ditulis setelah laporan mode
	// tersusun di bawah, supaya blok kelayakan / nutrisi ikut tersimpan dan
	// halaman detail bisa menampilkannya tanpa inferensi ulang.
	// Foto kembar memakai id lama di atas: hasil pindai tetap sama persis tapi
	// daftar riwayat tidak bertambah dua baris untuk satu foto.
	var pendingLog *models.ScanLog
	if in.Persist && !alreadyStored {
		pendingLog = &models.ScanLog{
			ID:             scanID,
			BoxID:          boxID,
			QRToken:        qrToken,
			BatchID:        strings.TrimSpace(batchID),
			ImageRef:       savedFileName,
			AIClass:        freshClass,
			AIConfidence:   freshConfidence,
			VisualScore:    score,
			HoldingTempC:   holdingTempC,
			ReleaseTempC:   releaseTempC,
			DurationMS:     durationMS,
			Verdict:        verdict,
			Reason:         note,
			ActorID:        actorID,
			CreatedAt:      now,
			Rating:         rating,
			Feedback:       feedback,
			MenuName:       menuName,
			MenuClass:      menuClass,
			MenuDisplay:    menuDisplay,
			MenuConfidence: menuConfidence,
			ScanMode:       mode,
			ImageMD5:       imageHash,
		}
	}
	result := &models.ScanResult{
		ID:                  scanID,
		BoxID:               boxID,
		QRToken:             qrToken,
		BatchID:             batchID,
		MenuName:            menuName,
		MenuClass:           menuClass,
		MenuDisplay:         menuDisplay,
		MenuConfidence:      menuConfidence,
		FreshnessClass:      freshClass,
		FreshnessDisplay:    freshDisplay,
		FreshnessConfidence: freshConfidence,
		BatchInfo:           batchInfo,
		ScannedAt:           now.In(wib).Format("15:04") + " WIB",
		Score:               score,
		Verdict:             verdict,
		VerdictLabel:        verdictLabel,
		ReleaseTemp:         derefFloat(releaseTempC),
		HoldTemp:            derefFloat(holdingTempC),
		Checks:              checks,
		Compartments:        compartments,
		Spoilage:            spoilageItems,
		SpoilageNote:        spoilageNote,
		Note:                note,
		AIClass:             freshClass,
		AIConfidence:        freshConfidence,
		AILatencyMS:         pred.LatencyMS,
		ScanMode:            mode,
		DuplicateImage:      alreadyStored,
	}

	// Makronutrien: utamakan total dari batch/resep; bila tidak ada, fallback
	// ke komposisi manual yang dikirim client.
	if batchInfo != nil && batchInfo.Macros != nil {
		result.Macros = batchInfo.Macros
		result.Nutrition = batchNutrition
		result.NutritionNote = batchNutritionNote
	} else if s.nutrition != nil && strings.TrimSpace(in.Items) != "" {
		matches, macros, nutritionNote, matchErr := s.nutrition.MatchItems(ctx, ParseItems(in.Items))
		if matchErr != nil {
			return nil, matchErr
		}
		if macros != nil {
			result.Macros = macros
			result.Nutrition = matches
			result.NutritionNote = nutritionNote
		}
	} else if len(batchNutrition) > 0 {
		result.Nutrition = batchNutrition
		result.NutritionNote = batchNutritionNote
	}
	if result.Macros == nil && batchInfo != nil && batchInfo.Macros != nil {
		result.Macros = batchInfo.Macros
	}
	if result.NutritionNote == "" && batchNutritionNote != "" {
		result.NutritionNote = batchNutritionNote
	}

	// Fallback utama: gizi per kelas yang dilampirkan layanan AI dari dataset
	// nutrisi 42 kelas. Nilainya sudah per 100 g sehingga diasumsikan 100 g.
	if result.Macros == nil && len(result.Nutrition) == 0 {
		if matches, macros := nutritionFromCompartments(compartments); macros != nil {
			result.Macros = macros
			result.Nutrition = matches
			result.NutritionNote = "Perkiraan dari kelas makanan hasil deteksi (nilai gizi per 100 g dari dataset 42 kelas)."
		}
	}

	// Fallback: bila gizi resep/komposisi manual dan kelas AI tidak tersedia,
	// perkirakan dari nama makanan yang dikenali AI per sekat (asumsi 100 g).
	if result.Macros == nil && len(result.Nutrition) == 0 && s.nutrition != nil {
		nutritionItems := detectedNutritionItems(compartments, menuDisplay)
		if len(nutritionItems) > 0 {
			matches, macros, nutritionNote, matchErr := s.nutrition.MatchItems(ctx, nutritionItems)
			if matchErr == nil {
				if macros != nil {
					result.Macros = macros
					result.Nutrition = matches
					result.NutritionNote = "Perkiraan dari nama makanan hasil deteksi (asumsi 100 g per item). " + nutritionNote
				} else if nutritionNote != "" {
					result.NutritionNote = nutritionNote
				}
			}
		}
	}

	if in.Persist {
		setCachedScan(dedupKey, result)
	}

	// Laporan mode dipilih ditempel setelah semua data turunan siap, supaya mode
	// nutrisi memakai makronutrisi final dan mode kelayakan memakai skor
	// kesegaran final.
	switch mode {
	case models.ScanModeNutrisi:
		result.Nutrisi = buildNutrisiReport(result)
	default:
		result.Kelayakan = buildKelayakanReport(result)
	}

	if pendingLog != nil {
		// Simpan hanya blok mode yang dipakai, supaya detail riwayat menampilkan
		// output yang sama persis dengan yang dilihat pengguna saat pindai.
		var report []byte
		if result.Nutrisi != nil {
			report, _ = json.Marshal(map[string]any{"mode": mode, "nutrisi": result.Nutrisi})
		} else if result.Kelayakan != nil {
			report, _ = json.Marshal(map[string]any{"mode": mode, "kelayakan": result.Kelayakan})
		}
		if len(report) > 0 {
			pendingLog.Report = report
		}
		if err := s.repo.InsertScan(ctx, pendingLog); err != nil {
			return nil, fmt.Errorf("menyimpan scan log: %w", err)
		}
	}

	return result, nil
}

// buildKelayakanReport menyusun keluaran mode kelayakan dari klasifikasi
// kesegaran dan konsistensi visual. Setiap indikator diturunkan dari angka yang
// benar-benar dihitung model; hal yang tidak terukur (jamur, lendir) tidak dikarang.
func buildKelayakanReport(r *models.ScanResult) *models.KelayakanReport {
	nama := strings.TrimSpace(r.MenuDisplay)
	if nama == "" && r.BatchInfo != nil {
		nama = strings.TrimSpace(r.BatchInfo.MenuName)
	}
	if nama == "" {
		nama = "Hidangan tidak teridentifikasi"
	}

	skor := math.Round(clampConfidence(r.Score) * 100)

	// Label kesegaran hanyalah prediksi visual, bukan penetapan keamanan pangan.
	// Label "stale/spoiled" tidak otomatis menjadikan hidangan tidak layak;
	// status tetap Waspada sampai petugas memverifikasi aroma dan tekstur.
	status := models.KelWaspada
	if isFreshClass(r.FreshnessClass) && r.FreshnessConfidence >= minFreshnessConfidence {
		status = models.KelLayak
	}

	indikator := []string{}

	if strings.TrimSpace(r.FreshnessClass) == "" {
		indikator = append(indikator, "Foto tidak cukup jelas untuk dinilai kesegaran; klasifikasi freshness tidak menghasilkan label.")
	} else if isSpoiledClass(r.FreshnessClass) {
		indikator = append(indikator, fmt.Sprintf(
			"Model kesegaran visual menandai %s (keyakinan %.0f%%, skor %.0f/100). Ini prediksi visual, bukan penetapan tidak layak konsumsi.",
			strings.TrimSpace(r.FreshnessDisplay), r.FreshnessConfidence*100, skor,
		))
	} else {
		indikator = append(indikator, fmt.Sprintf(
			"Klasifikasi kesegaran: %s (keyakinan %.0f%%, skor %.0f/100).",
			strings.TrimSpace(r.FreshnessDisplay), r.FreshnessConfidence*100, skor,
		))
	}

	if len(r.Compartments) > 0 {
		var match, review, mismatch, empty int
		for _, c := range r.Compartments {
			switch c.Status {
			case models.CompartmentStatusMatch:
				match++
			case models.CompartmentStatusReview:
				review++
			case models.CompartmentStatusMismatch:
				mismatch++
			case models.CompartmentStatusEmpty:
				empty++
			}
		}
		indikator = append(indikator, fmt.Sprintf(
			"Rincian %d sekat: %d cocok dengan menu, %d perlu ditinjau, %d tidak cocok, %d kosong.",
			len(r.Compartments), match, review, mismatch, empty,
		))
	}

	if strings.TrimSpace(r.MenuClass) == "" {
		indikator = append(indikator, "Hidangan tidak dikenali model menu pada keyakinan memadai; kelayakan dinilai dari tanda visual dan suhu saja.")
	} else {
		indikator = append(indikator, fmt.Sprintf(
			"Hidangan dikenali sebagai %s (keyakinan %.0f%%).",
			strings.TrimSpace(r.MenuDisplay), r.MenuConfidence*100,
		))
	}

	// Panduan penyimpanan per kelas bahan dari dataset spoilage, bukan asumsi.
	if len(r.Spoilage) > 0 {
		names := make([]string, 0, len(r.Spoilage))
		for _, item := range r.Spoilage {
			label := strings.TrimSpace(item.DisplayName)
			if label == "" {
				label = strings.ReplaceAll(item.ClassName, "_", " ")
			}
			names = append(names, label)
		}
		indikator = append(indikator, fmt.Sprintf(
			"Bahan terdeteksi untuk panduan penyimpanan: %s (suhu dan masa tahan acuan per bahan di bawah).",
			strings.Join(names, ", "),
		))
	}

	// Suhu adalah penyebab tidak layak yang paling sering terjadi di lapangan.
	if r.HoldTemp > 0 {
		if r.HoldTemp > 5 {
			indikator = append(indikator, fmt.Sprintf("Suhu holding %.1f °C berada di atas ambang 5 °C.", r.HoldTemp))
		} else {
			indikator = append(indikator, fmt.Sprintf("Suhu holding %.1f °C aman (≤ 5 °C).", r.HoldTemp))
		}
	}

	peringatan := ""
	rekomendasi := ""
	switch status {
	case models.KelTidakLayak:
		peringatan = "Suhu penyimpanan terukur melewati ambang aman. Tahan penyajian sampai petugas memverifikasi."
		rekomendasi = "Terapkan karantina pada menu Karantina di halaman Dapur SPPG, lalu minta verifikasi ulang oleh kepala sekolah."
	case models.KelWaspada:
		if isSpoiledClass(r.FreshnessClass) {
			peringatan = "Model kesegaran visual menandai kemungkinan penurunan kesegaran. Ini prediksi visual, bukan penetapan tidak layak konsumsi; cocokkan dengan panduan penyimpanan per bahan di bawah dan verifikasi langsung."
			rekomendasi = "Periksa aroma, tekstur, dan warna secara langsung. Bandingkan dengan suhu simpan dan masa tahan acuan tiap bahan. Bila masih sesuai, hidangan dapat disajikan; bila meragukan, karantina untuk verifikasi petugas."
		} else {
			peringatan = "Terdapat indikasi yang perlu diperiksa lebih lanjut sebelum makanan disajikan."
			rekomendasi = "Periksa kembali aroma, tekstur, dan warna makanan secara langsung. Bila tetap meragukan, lakukan karantina."
		}
	default:
		rekomendasi = "Makanan layak disajikan. Simpan pada suhu holding ≤ 5 °C dan gunakan pada hari yang sama."
	}
	if note := strings.TrimSpace(r.Note); note != "" {
		rekomendasi += " Catatan sistem: " + strings.TrimRight(note, ".") + "."
	}

	return &models.KelayakanReport{
		NamaHidrangan:      nama,
		StatusKelayakan:    status,
		SkorKesegaran:      skor,
		IndikatorVisual:    indikator,
		PeringatanKeamanan: peringatan,
		Rekomendasi:        rekomendasi,
		SpoilageItems:      r.Spoilage,
	}
}

// buildNutrisiReport menyusun keluaran mode nutrisi. Angka makronutrisi berasal
// dari dataset gizi per 100 g yang dicocokkan lewat nama bahan, bukan dari
// estimasi visual, jadi dapat dipertanggungjawabkan ke data resep.
func buildNutrisiReport(r *models.ScanResult) *models.NutrisiReport {
	nama := strings.TrimSpace(r.MenuDisplay)
	if nama == "" && r.BatchInfo != nil {
		nama = strings.TrimSpace(r.BatchInfo.MenuName)
	}
	if nama == "" {
		nama = "Hidangan tidak teridentifikasi"
	}

	bahan := make([]models.NutrisiBahan, 0, len(r.Nutrition))
	var totalGram float64
	for _, n := range r.Nutrition {
		label := strings.TrimSpace(n.Name)
		if label == "" {
			continue
		}
		if n.WeightG > 0 {
			totalGram += n.WeightG
		}
		bahan = append(bahan, models.NutrisiBahan{
			Bahan:         label,
			PorsiEstimasi: formatGram(n.WeightG),
			WeightG:       n.WeightG,
		})
	}

	makro := models.MakronutrisiReport{}
	if r.Macros != nil {
		makro = models.MakronutrisiReport{
			KaloriTotal: round1(r.Macros.Energy),
			Protein:     round1(r.Macros.Protein),
			Karbohidrat: round1(r.Macros.Carbs),
			Lemak:       round1(r.Macros.Fat),
			Serat:       round1(r.Macros.Fiber),
		}
	}

	// Ringkasan ditulis dari angka yang tersedia, bukan klaim marketing.
	var ringkasan string
	if r.Macros == nil && len(bahan) == 0 {
		ringkasan = "Data gizi tidak tersedia untuk hidangan ini. Pastikan resep atau komposisi bahan tercatat pada batch agar makronutrisi dapat dihitung."
	} else {
		parts := []string{fmt.Sprintf(
			"Perkiraan %d bahan dengan total %s menghasilkan sekitar %.0f kkal per porsi.",
			len(bahan), formatGram(totalGram), makro.KaloriTotal,
		)}
		if makro.Protein >= 20 {
			parts = append(parts, "Kandungan protein tinggi sehingga baik untuk pertumbuhan.")
		} else if makro.Protein > 0 {
			parts = append(parts, "Kandungan protein sedang, masih dapat dilengkapi lewat lauk hewani.")
		}
		if makro.Serat > 0 {
			parts = append(parts, fmt.Sprintf("Serat %.1f g membantu menjaga kenyangan sampai jam makan berikutnya.", makro.Serat))
		}
		if makro.Lemak > 25 {
			parts = append(parts, "Lemak cukup tinggi, sebaiknya kurangi porsi lemak dan tambah sayuran.")
		}
		ringkasan = strings.Join(parts, " ")
	}
	if strings.TrimSpace(r.NutritionNote) != "" {
		ringkasan += " " + strings.TrimSpace(r.NutritionNote)
	}

	return &models.NutrisiReport{
		NamaHidrangan:      nama,
		EstimasiBeratPorsi: formatGram(totalGram),
		RincianBahan:       bahan,
		Makronutrisi:       makro,
		RingkasanGizi:      ringkasan,
	}
}

// formatGram presents a weight estimate in the "~250 gram" shape the spec asks for.
func formatGram(weight float64) string {
	if weight <= 0 {
		return "tidak tersedia"
	}
	return fmt.Sprintf("~%d gram", int(math.Round(weight)))
}

// ListRecent returns the newest scan logs for the validator history view.
func (s *scanService) ListRecent(ctx context.Context, actorID string, limit int) ([]models.ScanLog, error) {
	return s.repo.ListRecentScans(ctx, actorID, limit)
}

func (s *scanService) UpdateFeedback(ctx context.Context, id string, rating int, feedback string, tempC *float64) error {
	return s.repo.UpdateScanFeedback(ctx, id, rating, feedback, tempC)
}

func (s *scanService) nextScanID(ctx context.Context) (string, error) {
	count, err := s.repo.CountToday(ctx)
	if err != nil {
		return "", err
	}
	return fmt.Sprintf("SCN-VLD-%s-%03d", time.Now().In(wib).Format("060102"), count+1), nil
}

// isFreshClass reports whether the top prediction means the food is fit to serve.
func isFreshClass(className string) bool {
	n := strings.ToLower(strings.TrimSpace(className))
	if n == "" {
		return false
	}
	if strings.HasPrefix(n, "stale") || strings.HasPrefix(n, "spoiled") ||
		strings.HasPrefix(n, "rotten") || strings.HasPrefix(n, "bad") || n == "busuk" {
		return false
	}
	return strings.HasPrefix(n, "fresh") || n == "segar"
}

func isSpoiledClass(className string) bool {
	n := strings.ToLower(strings.TrimSpace(className))
	return strings.HasPrefix(n, "spoiled") || strings.HasPrefix(n, "stale") ||
		strings.HasPrefix(n, "rotten") || strings.HasPrefix(n, "bad") || n == "busuk"
}

func isInvalidMenuClass(className string) bool {
	switch strings.ToLower(strings.TrimSpace(className)) {
	case "train", "test", "valid", "val":
		return true
	default:
		return false
	}
}

func clampConfidence(value float64) float64 {
	if math.IsNaN(value) || math.IsInf(value, 0) || value < 0 {
		return 0
	}
	if value > 1 {
		return 1
	}
	return value
}

func probabilityForClass(probabilities map[string]float64, names ...string) float64 {
	for key, value := range probabilities {
		for _, name := range names {
			if strings.EqualFold(strings.TrimSpace(key), name) {
				return clampConfidence(value)
			}
		}
	}
	return 0
}

func menuDisplayName(className string) string {
	className = strings.TrimSpace(className)
	if className == "" {
		return ""
	}
	return strings.Title(strings.ReplaceAll(strings.ReplaceAll(className, "_", " "), "-", " "))
}

// displayMenuName memakai nama tampilan Indonesia dari layanan AI bila tersedia;
// layanan AI lawas yang tidak mengirimkannya jatuh ke menuDisplayName.
func displayMenuName(displayName, className string) string {
	if name := strings.TrimSpace(displayName); name != "" {
		return name
	}
	return menuDisplayName(className)
}

// detectedNutritionItems menyusun daftar bahan untuk lookup gizi dari nama
// makanan yang dikenali AI. Mengutamakan nama tampilan tiap sekat
// (PredictedDisplay, bahasa Indonesia) lalu jatuh ke nama menu utama. Berat
// default 100 g karena dataset gizi dinyatakan per 100 g.
func detectedNutritionItems(compartments []models.CompartmentMatch, menuDisplay string) []ItemRequest {
	items := make([]ItemRequest, 0, len(compartments)+1)
	seen := make(map[string]bool)
	add := func(name string) {
		name = strings.TrimSpace(name)
		if name == "" {
			return
		}
		key := strings.ToLower(name)
		if seen[key] {
			return
		}
		seen[key] = true
		items = append(items, ItemRequest{Name: name, WeightG: 100})
	}
	for _, comp := range compartments {
		if comp.Empty {
			continue
		}
		name := strings.TrimSpace(comp.PredictedDisplay)
		if name == "" {
			name = strings.TrimSpace(comp.Predicted)
		}
		add(name)
	}
	if len(items) == 0 {
		add(menuDisplay)
	}
	return items
}

var ingredientWeightPattern = regexp.MustCompile(`(?i)(\d+(?:[.,]\d+)?)\s*(?:g|gram)`)

func resolveBatchIngredients(batch *models.ScanBatchInfo) []ItemRequest {
	if batch == nil {
		return nil
	}
	var payload any
	if len(batch.RecipeData) > 0 && json.Unmarshal(batch.RecipeData, &payload) == nil {
		if object, ok := payload.(map[string]any); ok {
			payload = object["ingredients"]
		}
		if entries, ok := payload.([]any); ok {
			var out []ItemRequest
			for _, entry := range entries {
				item := parseRecipeIngredient(entry)
				if item.Name != "" && item.WeightG > 0 {
					out = append(out, item)
				}
			}
			if len(out) > 0 {
				return out
			}
		}
	}
	var out []ItemRequest
	for _, component := range batch.Components {
		item := parseComponentIngredient(component)
		if item.Name != "" && item.WeightG > 0 {
			out = append(out, item)
		}
	}
	return out
}

func parseRecipeIngredient(value any) ItemRequest {
	if text, ok := value.(string); ok {
		return parseComponentIngredient(text)
	}
	object, ok := value.(map[string]any)
	if !ok {
		return ItemRequest{}
	}
	name := firstString(object, "name", "ingredient", "item", "food", "nama")
	weight := 0.0
	for _, key := range []string{"weightG", "weight_g", "grams", "amount_g", "quantity_g", "amount", "quantity"} {
		if raw, exists := object[key]; exists {
			if n, ok := raw.(float64); ok {
				weight = n
				break
			}
			if text, ok := raw.(string); ok {
				if match := ingredientWeightPattern.FindStringSubmatch(text); len(match) > 1 {
					weight, _ = strconv.ParseFloat(strings.ReplaceAll(match[1], ",", "."), 64)
				} else {
					weight, _ = strconv.ParseFloat(strings.TrimSpace(text), 64)
				}
				break
			}
		}
	}
	return ItemRequest{Name: name, WeightG: weight}
}

func firstString(values map[string]any, keys ...string) string {
	for _, key := range keys {
		if value, ok := values[key].(string); ok && strings.TrimSpace(value) != "" {
			return strings.TrimSpace(value)
		}
	}
	return ""
}

func parseComponentIngredient(component string) ItemRequest {
	component = strings.TrimSpace(component)
	if component == "" {
		return ItemRequest{}
	}
	match := ingredientWeightPattern.FindStringSubmatch(component)
	if len(match) < 2 {
		return ItemRequest{Name: component}
	}
	weight, _ := strconv.ParseFloat(strings.ReplaceAll(match[1], ",", "."), 64)
	nameEnd := ingredientWeightPattern.FindStringIndex(component)[0]
	if paren := strings.Index(component, "("); paren >= 0 && paren < nameEnd {
		nameEnd = paren
	}
	name := strings.TrimSpace(strings.TrimSuffix(strings.TrimSpace(component[:nameEnd]), "("))
	return ItemRequest{Name: name, WeightG: weight}
}

func derefFloat(v *float64) float64 {
	if v == nil {
		return 0
	}
	return *v
}

func (s *scanService) DeleteScan(ctx context.Context, actorID, id string) error {
	imageRef, err := s.repo.DeleteScan(ctx, actorID, id)
	if err != nil {
		return err
	}
	if imageRef != "" {
		deleteUploadedImage(imageRef)
	}
	return nil
}

func (s *scanService) DeleteAllScans(ctx context.Context, actorID string) error {
	imageRefs, err := s.repo.DeleteAllScans(ctx, actorID)
	if err != nil {
		return err
	}
	for _, ref := range imageRefs {
		deleteUploadedImage(ref)
	}
	return nil
}

// saveUploadedImage menyimpan bytes gambar ke folder uploads/ di direktori kerja.
func saveUploadedImage(data []byte, fileName string) error {
	const uploadDir = "uploads"
	if err := os.MkdirAll(uploadDir, 0755); err != nil {
		return fmt.Errorf("membuat folder uploads: %w", err)
	}
	dest := filepath.Join(uploadDir, fileName)
	return os.WriteFile(dest, data, 0644)
}

func deleteUploadedImage(fileName string) {
	if fileName == "" {
		return
	}
	cleanName := filepath.Base(fileName)
	_ = os.Remove(filepath.Join("uploads", cleanName))
}

type scanDedupEntry struct {
	result    *models.ScanResult
	createdAt time.Time
}

// duplicateScanWindow adalah rentang waktu foto yang sama dianggap duplikat.
// Cukup lebar untuk menutup klik ganda, retry jaringan, dan render ulang
// -dropdown, tetapi tetap sempit supaya validator boleh memindai ulang foto
// yang sama setelah memang melakukan pemeriksaan ulang sendiri.
const duplicateScanWindow = 2 * time.Minute

var (
	dedupMu    sync.Mutex
	dedupCache = make(map[string]scanDedupEntry)
)

func getCachedScan(key string) *models.ScanResult {
	dedupMu.Lock()
	defer dedupMu.Unlock()
	entry, ok := dedupCache[key]
	if !ok {
		return nil
	}
	if time.Since(entry.createdAt) > 5*time.Second {
		delete(dedupCache, key)
		return nil
	}
	return entry.result
}

func setCachedScan(key string, res *models.ScanResult) {
	dedupMu.Lock()
	defer dedupMu.Unlock()
	now := time.Now()
	for k, v := range dedupCache {
		if now.Sub(v.createdAt) > time.Minute {
			delete(dedupCache, k)
		}
	}
	dedupCache[key] = scanDedupEntry{
		result:    res,
		createdAt: now,
	}
}

// nutritionFromCompartments menjumlahkan gizi per kelas yang dilampirkan
// layanan AI. Nilai dataset dinyatakan per 100 g, jadi tiap sekat dihitung
// sebagai porsi 100 g dan duplikat kelas yang sama tidak dihitung dua kali.
func nutritionFromCompartments(compartments []models.CompartmentMatch) ([]models.NutritionMatch, *models.Macros) {
	var matches []models.NutritionMatch
	seen := make(map[string]bool)
	for _, comp := range compartments {
		if comp.Empty || comp.Nutrition == nil {
			continue
		}
		n := comp.Nutrition
		if n.Calories == 0 && n.Protein == 0 && n.Carbs == 0 && n.Fat == 0 {
			continue
		}
		name := strings.TrimSpace(n.DisplayName)
		if name == "" {
			name = strings.ReplaceAll(n.ClassName, "_", " ")
		}
		key := strings.ToLower(strings.TrimSpace(name))
		if key == "" || seen[key] {
			continue
		}
		seen[key] = true
		matches = append(matches, models.NutritionMatch{
			Name:      name,
			MatchedTo: "dataset gizi 42 kelas",
			WeightG:   100,
			Energy:    round1(n.Calories),
			Protein:   round1(n.Protein),
			Fat:       round1(n.Fat),
			Carbs:     round1(n.Carbs),
		})
	}
	if len(matches) == 0 {
		return nil, nil
	}

	total := &models.Macros{}
	for _, m := range matches {
		total.Energy += m.Energy
		total.Protein += m.Protein
		total.Fat += m.Fat
		total.Carbs += m.Carbs
	}
	total.Energy = round1(total.Energy)
	total.Protein = round1(total.Protein)
	total.Fat = round1(total.Fat)
	total.Carbs = round1(total.Carbs)
	return matches, total
}

// collectSpoilage mengumpulkan informasi pembusukan unik dari sekat yang
// berisi makanan.
func collectSpoilage(compartments []models.CompartmentMatch) []models.SpoilageInfo {
	var out []models.SpoilageInfo
	seen := make(map[string]bool)
	for _, comp := range compartments {
		if comp.Empty || comp.Spoilage == nil {
			continue
		}
		key := strings.ToLower(strings.TrimSpace(comp.Spoilage.ClassName))
		if key == "" || seen[key] {
			continue
		}
		seen[key] = true
		out = append(out, *comp.Spoilage)
	}
	return out
}

// summarizeSpoilage merangkum umur simpan dan tingkat risiko tiap kelas.
func summarizeSpoilage(items []models.SpoilageInfo) string {
	if len(items) == 0 {
		return ""
	}
	parts := make([]string, 0, len(items))
	highRisk := 0
	for _, item := range items {
		label := strings.TrimSpace(item.DisplayName)
		if label == "" {
			label = strings.ReplaceAll(item.ClassName, "_", " ")
		}
		detail := label
		if item.MaxFridgeDays > 0 {
			detail += fmt.Sprintf(" (kulkas %g hari", item.MaxFridgeDays)
			if item.MaxFreezerMonths > 0 {
				detail += fmt.Sprintf(", freezer %g bulan", item.MaxFreezerMonths)
			}
			detail += ")"
		}
		if strings.TrimSpace(item.Risk) != "" {
			detail += " · risiko " + strings.TrimSpace(item.Risk)
		}
		parts = append(parts, detail)
		if strings.Contains(strings.ToLower(item.Risk), "high") {
			highRisk++
		}
	}
	note := strings.Join(parts, "; ")
	if highRisk > 0 {
		note += fmt.Sprintf(" · %d kelas berisiko tinggi, utamakan pemeriksaan aroma dan tekstur", highRisk)
	}
	return note
}
