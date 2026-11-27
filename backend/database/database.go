package database

import (
	"backend/config"
	"backend/models"
	"context"
	"encoding/csv"
	"errors"
	"fmt"
	"log"
	"os"
	"strconv"
	"strings"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgxpool"
	"golang.org/x/crypto/bcrypt"
)

var pool *pgxpool.Pool

// Connect opens the PostgreSQL connection pool using the given configuration.
func Connect(ctx context.Context, cfg *config.Config) error {
	dsn := cfg.DatabaseURL
	if dsn == "" {
		dsn = fmt.Sprintf(
			"host=%s port=%d user=%s password=%s dbname=%s sslmode=%s",
			cfg.DBHost, cfg.DBPort, cfg.DBUser, cfg.DBPassword, cfg.DBName, cfg.DBSSLMode,
		)
	}

	p, err := pgxpool.New(ctx, dsn)
	if err != nil {
		return fmt.Errorf("membuat connection pool: %w", err)
	}
	if err := p.Ping(ctx); err != nil {
		return fmt.Errorf("koneksi database gagal: %w", err)
	}

	pool = p
	return nil
}

// Pool exposes the shared connection pool.
func Pool() *pgxpool.Pool {
	return pool
}

// Close shuts down the connection pool.
func Close() {
	if pool != nil {
		pool.Close()
	}
}

// RecordAuditLog inserts an audit event record into audit_logs table.
func RecordAuditLog(ctx context.Context, actorID, action, target, detail string) error {
	if pool == nil {
		return errors.New("database pool not initialized")
	}
	id := "AUDIT-" + uuid.New().String()[:8]
	_, err := pool.Exec(ctx, `
		INSERT INTO audit_logs (id, actor_id, action, target, detail, at)
		VALUES ($1, $2, $3, $4, $5, NOW())
	`, id, actorID, action, target, detail)
	return err
}

const schema = `
CREATE TABLE IF NOT EXISTS users (
	id            TEXT PRIMARY KEY,
	full_name     TEXT NOT NULL,
	email         TEXT UNIQUE NOT NULL,
	password_hash TEXT NOT NULL,
	role          TEXT NOT NULL CHECK (role IN ('superadmin','sppg','validator')),
	npsn          TEXT NOT NULL DEFAULT '',
	school_name   TEXT NOT NULL DEFAULT '',
	sppg_id       TEXT NOT NULL DEFAULT '',
	status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','pending','blacklisted')),
	created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS refresh_tokens (
	id         TEXT PRIMARY KEY,
	user_id    TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
	token_hash TEXT NOT NULL UNIQUE,
	expires_at TIMESTAMPTZ NOT NULL,
	revoked    BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS audit_logs (
	id       TEXT PRIMARY KEY,
	actor_id TEXT NOT NULL,
	action   TEXT NOT NULL,
	target   TEXT,
	detail   TEXT,
	at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scan_logs (
	id             TEXT PRIMARY KEY,
	box_id         TEXT NOT NULL DEFAULT '',
	qr_token       TEXT NOT NULL DEFAULT '',
	batch_id       TEXT NOT NULL DEFAULT '',
	image_ref      TEXT NOT NULL DEFAULT '',
	ai_class       TEXT NOT NULL DEFAULT '',
	ai_confidence  DOUBLE PRECISION NOT NULL DEFAULT 0,
	visual_score   DOUBLE PRECISION NOT NULL DEFAULT 0,
	holding_temp_c DOUBLE PRECISION,
	release_temp_c DOUBLE PRECISION,
	duration_ms    INT,
	verdict        TEXT NOT NULL CHECK (verdict IN ('layak','peringatan','tolak')),
	reason         TEXT NOT NULL DEFAULT '',
	menu_name      TEXT NOT NULL DEFAULT '',
	menu_class     TEXT NOT NULL DEFAULT '',
	menu_display   TEXT NOT NULL DEFAULT '',
	menu_confidence DOUBLE PRECISION NOT NULL DEFAULT 0,
	actor_id       TEXT NOT NULL,
	created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS nutrition_items (
	name         TEXT PRIMARY KEY,
	calories     DOUBLE PRECISION NOT NULL DEFAULT 0,
	protein      DOUBLE PRECISION NOT NULL DEFAULT 0,
	fat          DOUBLE PRECISION NOT NULL DEFAULT 0,
	carbohydrate DOUBLE PRECISION NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS spoilage_items (
	class_name          TEXT PRIMARY KEY,
	display_name        TEXT NOT NULL DEFAULT '',
	category            TEXT NOT NULL DEFAULT '',
	storage_temperature TEXT NOT NULL DEFAULT '',
	max_fridge_days     DOUBLE PRECISION NOT NULL DEFAULT 0,
	max_freezer_months  DOUBLE PRECISION NOT NULL DEFAULT 0,
	visual_signs        TEXT NOT NULL DEFAULT '',
	odor_signs          TEXT NOT NULL DEFAULT '',
	risk                TEXT NOT NULL DEFAULT '',
	guideline           TEXT NOT NULL DEFAULT ''
);
`

// Migrate creates the schema (idempotent).
func Migrate(ctx context.Context) error {
	_, err := pool.Exec(ctx, schema)
	if err != nil {
		return fmt.Errorf("migrasi schema gagal: %w", err)
	}

	// Tambahkan kolom baru tanpa menghancurkan data
	_, _ = pool.Exec(ctx, "ALTER TABLE scan_logs ADD COLUMN IF NOT EXISTS rating INT DEFAULT 0;")
	_, _ = pool.Exec(ctx, "ALTER TABLE scan_logs ADD COLUMN IF NOT EXISTS feedback TEXT DEFAULT '';")

	return nil
}

type seedUser struct {
	ID, FullName, Email, Password, Role, NPSN, SchoolName, SppgID string
}

// Seed inserts the demo accounts when the users table is empty.
func Seed(ctx context.Context) error {
	var count int
	if err := pool.QueryRow(ctx, "SELECT COUNT(*) FROM users").Scan(&count); err != nil {
		return fmt.Errorf("menghitung users: %w", err)
	}
	if count > 0 {
		return nil
	}

	seeds := []seedUser{
		{ID: "usr-superadmin-001", FullName: "Bambang Soediro", Email: "superadmin@kawangizi.id", Password: "SuperAdmin123!", Role: models.RoleSuperadmin},
		{ID: "usr-sppg-001", FullName: "SPPG 01 Menteng Jaya Mandiri", Email: "dapur@sppg01.id", Password: "Sppg123!", Role: models.RoleSppg, SppgID: "SPPG-01"},
		{ID: "usr-validator-001", FullName: "Ibu Siti Aminah, S.Pd.", Email: "validator@sdn01menteng.sch.id", Password: "Validator123!", Role: models.RoleValidator, NPSN: "33.210.130", SchoolName: "SDN Menteng 01 Pagi", SppgID: "SPPG-01"},
	}

	for _, s := range seeds {
		hash, err := bcrypt.GenerateFromPassword([]byte(s.Password), bcrypt.DefaultCost)
		if err != nil {
			return fmt.Errorf("hash password %s: %w", s.Email, err)
		}
		_, err = pool.Exec(ctx, `
			INSERT INTO users (id, full_name, email, password_hash, role, npsn, school_name, sppg_id, status)
			VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'active')`,
			s.ID, s.FullName, s.Email, string(hash), s.Role, s.NPSN, s.SchoolName, s.SppgID,
		)
		if err != nil {
			return fmt.Errorf("seed user %s: %w", s.Email, err)
		}
	}

	log.Printf("✅ Seed %d akun demo selesai\n", len(seeds))
	return nil
}

// readCSVRecords membaca CSV dengan header fleksibel (nama kolom apa pun
// urutannya) dan mengembalikan peta indeks kolom ternormalisasi + baris data.
func readCSVRecords(path string) (map[string]int, [][]string, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, nil, err
	}
	defer file.Close()

	reader := csv.NewReader(file)
	reader.TrimLeadingSpace = true
	reader.FieldsPerRecord = -1

	records, err := reader.ReadAll()
	if err != nil {
		return nil, nil, err
	}
	if len(records) == 0 {
		return map[string]int{}, nil, nil
	}

	columns := make(map[string]int, len(records[0]))
	for index, name := range records[0] {
		key := strings.ToLower(strings.TrimSpace(name))
		key = strings.NewReplacer(" ", "_", "-", "_").Replace(key)
		columns[key] = index
	}
	return columns, records[1:], nil
}

// csvField mengambil nilai kolom pertama yang cocok dari daftar alias.
func csvField(row []string, columns map[string]int, keys ...string) string {
	for _, key := range keys {
		if index, ok := columns[key]; ok && index < len(row) {
			return strings.TrimSpace(row[index])
		}
	}
	return ""
}

func parseCSVFloat(value string) (float64, bool) {
	value = strings.TrimSpace(strings.ReplaceAll(value, ",", "."))
	if value == "" {
		return 0, false
	}
	parsed, err := strconv.ParseFloat(value, 64)
	if err != nil {
		return 0, false
	}
	return parsed, true
}

// SeedNutrition menyinkronkan nutrition_items dari CSV dataset gizi.
// Format utama adalah nutrisi_42cls_selaras.csv
// (kelas_model,nama_tampil,...,kalori,protein,karbo,lemak); format lama
// (Calories,Proteins,Fat,Carbohydrate,Name) tetap diterima agar deploy lama
// tidak gagal. Setiap boot memperbarui data agar web dan mobile menghitung
// makro dari versi dataset yang sama.
func SeedNutrition(ctx context.Context, path string) error {
	columns, rows, err := readCSVRecords(path)
	if err != nil {
		log.Printf("⚠️ Dataset gizi %q tidak ditemukan — tabel nutrition_items kosong\n", path)
		return nil
	}

	var items []models.NutritionItem
	seen := make(map[string]bool)
	skipped := 0
	add := func(name string, item models.NutritionItem) {
		name = strings.TrimSpace(name)
		if name == "" || seen[name] {
			return
		}
		item.Name = name
		seen[name] = true
		items = append(items, item)
	}
	for _, row := range rows {
		status := strings.ToUpper(csvField(row, columns, "status"))
		calories, okCal := parseCSVFloat(csvField(row, columns, "kalori", "calories"))
		protein, okPro := parseCSVFloat(csvField(row, columns, "protein", "proteins"))
		fat, okFat := parseCSVFloat(csvField(row, columns, "lemak", "fat"))
		carbs, okCarb := parseCSVFloat(csvField(row, columns, "karbo", "carbohydrate"))
		if !okCal || !okPro || !okFat || !okCarb {
			skipped++
			continue
		}
		// Baris KOSONG_0 berarti kelas belum punya data gizi; jangan dimasukkan
		// agar pencocokan tidak menghasilkan angka nol yang menyesatkan.
		if status == "KOSONG_0" || (calories == 0 && protein == 0 && fat == 0 && carbs == 0) {
			skipped++
			continue
		}
		classKey := csvField(row, columns, "kelas_model")
		name := csvField(row, columns, "nama_tampil", "name")
		if name == "" {
			name = strings.ReplaceAll(classKey, "_", " ")
		}
		item := models.NutritionItem{
			Calories:     calories,
			Protein:      protein,
			Fat:          fat,
			Carbohydrate: carbs,
		}
		add(name, item)
		// Simpan juga kunci kelas (garis bawah -> spasi) sebagai alias agar
		// nama kelas model dan nama tampilan sama-sama bisa dicocokkan.
		if alias := strings.TrimSpace(strings.ReplaceAll(classKey, "_", " ")); alias != "" {
			add(alias, item)
		}
	}

	if len(items) == 0 {
		log.Printf("⚠️ Tidak ada baris valid di %s — tabel nutrition_items kosong\n", path)
		return nil
	}

	tx, err := pool.Begin(ctx)
	if err != nil {
		return fmt.Errorf("memulai transaksi seed gizi: %w", err)
	}
	defer tx.Rollback(ctx)
	if _, err := tx.Exec(ctx, `DELETE FROM nutrition_items`); err != nil {
		return fmt.Errorf("mengosongkan salinan dataset gizi: %w", err)
	}

	for _, item := range items {
		if _, err := tx.Exec(ctx, `
			INSERT INTO nutrition_items (name, calories, protein, fat, carbohydrate)
			VALUES ($1, $2, $3, $4, $5)
			ON CONFLICT (name) DO UPDATE SET
				calories = EXCLUDED.calories,
				protein = EXCLUDED.protein,
				fat = EXCLUDED.fat,
				carbohydrate = EXCLUDED.carbohydrate`,
			item.Name, item.Calories, item.Protein, item.Fat, item.Carbohydrate); err != nil {
			return fmt.Errorf("seed gizi %q: %w", item.Name, err)
		}
	}

	if err := tx.Commit(ctx); err != nil {
		return fmt.Errorf("menutup transaksi seed gizi: %w", err)
	}
	log.Printf("✅ Seed %d item gizi dari %s (%d baris dilewati)\n", len(items), path, skipped)
	return nil
}

// SeedSpoilage menyinkronkan spoilage_items dari CSV informasi pembusukan
// (spoilage_42cls_selaras.csv). Data ini menjadi acuan suhu penyimpanan,
// umur simpan, tanda visual/aroma, dan tingkat risiko tiap kelas menu.
func SeedSpoilage(ctx context.Context, path string) error {
	columns, rows, err := readCSVRecords(path)
	if err != nil {
		log.Printf("⚠️ Dataset spoilage %q tidak ditemukan — tabel spoilage_items kosong\n", path)
		return nil
	}

	var items []models.SpoilageItem
	skipped := 0
	for _, row := range rows {
		classKey := strings.ToLower(strings.TrimSpace(csvField(row, columns, "kelas_model")))
		if classKey == "" {
			skipped++
			continue
		}
		fridge, _ := parseCSVFloat(csvField(row, columns, "max_fridge_days"))
		freezer, _ := parseCSVFloat(csvField(row, columns, "max_freezer_months"))
		display := csvField(row, columns, "nama_tampil")
		if display == "" {
			display = strings.ReplaceAll(classKey, "_", " ")
		}
		items = append(items, models.SpoilageItem{
			ClassName:          classKey,
			DisplayName:        display,
			Category:           csvField(row, columns, "category"),
			StorageTemperature: csvField(row, columns, "storage_temperature_c"),
			MaxFridgeDays:      fridge,
			MaxFreezerMonths:   freezer,
			VisualSigns:        csvField(row, columns, "spoilage_visual_signs"),
			OdorSigns:          csvField(row, columns, "spoilage_odor_signs"),
			Risk:               csvField(row, columns, "risk"),
			Guideline:          csvField(row, columns, "guideline"),
		})
	}

	if len(items) == 0 {
		log.Printf("⚠️ Tidak ada baris valid di %s — tabel spoilage_items kosong\n", path)
		return nil
	}

	tx, err := pool.Begin(ctx)
	if err != nil {
		return fmt.Errorf("memulai transaksi seed spoilage: %w", err)
	}
	defer tx.Rollback(ctx)
	if _, err := tx.Exec(ctx, `DELETE FROM spoilage_items`); err != nil {
		return fmt.Errorf("mengosongkan salinan dataset spoilage: %w", err)
	}

	for _, item := range items {
		if _, err := tx.Exec(ctx, `
			INSERT INTO spoilage_items (class_name, display_name, category, storage_temperature,
				max_fridge_days, max_freezer_months, visual_signs, odor_signs, risk, guideline)
			VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
			ON CONFLICT (class_name) DO UPDATE SET
				display_name = EXCLUDED.display_name,
				category = EXCLUDED.category,
				storage_temperature = EXCLUDED.storage_temperature,
				max_fridge_days = EXCLUDED.max_fridge_days,
				max_freezer_months = EXCLUDED.max_freezer_months,
				visual_signs = EXCLUDED.visual_signs,
				odor_signs = EXCLUDED.odor_signs,
				risk = EXCLUDED.risk,
				guideline = EXCLUDED.guideline`,
			item.ClassName, item.DisplayName, item.Category, item.StorageTemperature,
			item.MaxFridgeDays, item.MaxFreezerMonths, item.VisualSigns, item.OdorSigns,
			item.Risk, item.Guideline); err != nil {
			return fmt.Errorf("seed spoilage %q: %w", item.ClassName, err)
		}
	}

	if err := tx.Commit(ctx); err != nil {
		return fmt.Errorf("menutup transaksi seed spoilage: %w", err)
	}
	log.Printf("✅ Seed %d item spoilage dari %s (%d baris dilewati)\n", len(items), path, skipped)
	return nil
}
