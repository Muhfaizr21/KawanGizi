package services

import (
	"context"
	"encoding/csv"
	"os"
	"strconv"
	"strings"
	"testing"

	"backend/models"
)

type nutritionRepoStub struct {
	items []models.NutritionItem
	err   error
}

func (r *nutritionRepoStub) All(context.Context) ([]models.NutritionItem, error) {
	return r.items, r.err
}

// loadNutritionDataset membaca nutrisi_42cls_selaras.csv dengan aturan identik
// dengan SeedNutrition supaya test mencerminkan data yang benar-benar ada di
// server. Baris KOSONG_0 dilewati karena tidak punya data gizi.
func loadNutritionDataset(t *testing.T) ([]models.NutritionItem, map[string]models.NutritionItem) {
	t.Helper()
	file, err := os.Open("../data/nutrisi_42cls_selaras.csv")
	if err != nil {
		t.Skipf("dataset gizi tidak tersedia: %v", err)
	}
	defer file.Close()

	reader := csv.NewReader(file)
	reader.TrimLeadingSpace = true
	reader.FieldsPerRecord = -1
	records, err := reader.ReadAll()
	if err != nil {
		t.Fatal(err)
	}
	if len(records) == 0 {
		t.Fatal("dataset gizi kosong")
	}

	columns := make(map[string]int)
	for i, name := range records[0] {
		columns[strings.ToLower(strings.TrimSpace(name))] = i
	}
	field := func(row []string, key string) string {
		if i, ok := columns[key]; ok && i < len(row) {
			return strings.TrimSpace(row[i])
		}
		return ""
	}
	parse := func(v string) (float64, bool) {
		v = strings.ReplaceAll(v, ",", ".")
		if v == "" {
			return 0, false
		}
		f, err := strconv.ParseFloat(v, 64)
		return f, err == nil
	}

	var items []models.NutritionItem
	byName := make(map[string]models.NutritionItem)
	for _, row := range records[1:] {
		if strings.EqualFold(field(row, "status"), "KOSONG_0") {
			continue
		}
		cal, ok1 := parse(field(row, "kalori"))
		pro, ok2 := parse(field(row, "protein"))
		fat, ok3 := parse(field(row, "lemak"))
		carb, ok4 := parse(field(row, "karbo"))
		if !ok1 || !ok2 || !ok3 || !ok4 {
			continue
		}
		name := field(row, "nama_tampil")
		if name == "" {
			continue
		}
		item := models.NutritionItem{
			Name: name, Calories: cal, Protein: pro, Fat: fat, Carbohydrate: carb,
		}
		items = append(items, item)
		byName[name] = item
	}
	return items, byName
}

// TestDetectedModelClassesResolveToDataset memastikan setiap nama tampilan pada
// dataset gizi 42 kelas dapat dicocokkan, sehingga kartu gizi terisi pada
// pemindaian tanpa batch.
func TestDetectedModelClassesResolveToDataset(t *testing.T) {
	items, byName := loadNutritionDataset(t)
	if len(items) == 0 {
		t.Skip("tidak ada baris gizi valid")
	}

	svc := NewNutritionService(&nutritionRepoStub{items: items})
	requests := make([]ItemRequest, 0, len(byName))
	for name := range byName {
		requests = append(requests, ItemRequest{Name: name, WeightG: 100})
	}

	matches, macros, note, err := svc.MatchItems(context.Background(), requests)
	if err != nil {
		t.Fatal(err)
	}

	matched := map[string]bool{}
	for _, m := range matches {
		matched[m.Name] = true
	}
	var unmatched []string
	for name := range byName {
		if !matched[name] {
			unmatched = append(unmatched, name)
		}
	}
	if len(unmatched) > 0 {
		t.Fatalf("nama makanan terdeteksi gagal dicocokkan ke dataset: %v (note=%q)", unmatched, note)
	}
	if macros == nil || macros.Energy <= 0 {
		t.Fatalf("expected positive macros from detected names, got %+v", macros)
	}
}

// TestNutritionServiceKnownValues memastikan nilai gizi terbaca sesuai CSV.
func TestNutritionServiceKnownValues(t *testing.T) {
	items, _ := loadNutritionDataset(t)
	if len(items) == 0 {
		t.Skip("tidak ada baris gizi valid")
	}

	svc := NewNutritionService(&nutritionRepoStub{items: items})
	matches, _, _, err := svc.MatchItems(context.Background(), []ItemRequest{
		{Name: "Nasi Putih", WeightG: 100},
		{Name: "Ayam Goreng", WeightG: 100},
	})
	if err != nil {
		t.Fatal(err)
	}
	byName := make(map[string]models.NutritionMatch, len(matches))
	for _, m := range matches {
		byName[m.Name] = m
	}
	nasi, ok := byName["Nasi Putih"]
	if !ok {
		t.Fatalf("Nasi Putih tidak cocok, hasil: %+v", matches)
	}
	if nasi.Energy <= 0 {
		t.Fatalf("Nasi Putih harus punya kalori > 0, dapat %+v", nasi)
	}
	if _, ok := byName["Ayam Goreng"]; !ok {
		t.Fatalf("Ayam Goreng tidak cocok, hasil: %+v", matches)
	}
}
