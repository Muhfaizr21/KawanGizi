package models

// NutritionItem adalah satu baris dataset gizi (nilai per 100 g bahan).
// Sumber: backend/data/nutrisi_42cls_selaras.csv.
type NutritionItem struct {
	Name         string  `json:"name"`
	Calories     float64 `json:"calories"`
	Protein      float64 `json:"protein"`
	Fat          float64 `json:"fat"`
	Carbohydrate float64 `json:"carbohydrate"`
}

// SpoilageItem adalah satu baris dataset informasi pembusukan per kelas menu.
// Sumber: backend/data/spoilage_42cls_selaras.csv.
type SpoilageItem struct {
	ClassName          string  `json:"className"`
	DisplayName        string  `json:"displayName"`
	Category           string  `json:"category"`
	StorageTemperature string  `json:"storageTemperature"`
	MaxFridgeDays      float64 `json:"maxFridgeDays"`
	MaxFreezerMonths   float64 `json:"maxFreezerMonths"`
	VisualSigns        string  `json:"visualSigns"`
	OdorSigns          string  `json:"odorSigns"`
	Risk               string  `json:"risk"`
	Guideline          string  `json:"guideline"`
}

// NutritionInfo adalah nilai gizi per 100 g untuk satu kelas model, dikirim
// layanan AI dari nutrisi_42cls_selaras.csv.
type NutritionInfo struct {
	ClassName   string  `json:"kelas_model"`
	DisplayName string  `json:"nama_tampil"`
	Status      string  `json:"status"`
	Calories    float64 `json:"kalori"`
	Protein     float64 `json:"protein"`
	Carbs       float64 `json:"karbo"`
	Fat         float64 `json:"lemak"`
	PerGram     float64 `json:"per_gram"`
}

// SpoilageInfo adalah informasi pembusukan satu kelas model, dikirim layanan
// AI dari spoilage_42cls_selaras.csv.
type SpoilageInfo struct {
	ClassName          string  `json:"kelas_model"`
	DisplayName        string  `json:"nama_tampil"`
	SourceFoodItem     string  `json:"sumber_food_item"`
	MatchMethod        string  `json:"metode_cocok"`
	Category           string  `json:"category"`
	StorageTemperature string  `json:"storage_temperature_C"`
	MaxFridgeDays      float64 `json:"max_fridge_days"`
	MaxFreezerMonths   float64 `json:"max_freezer_months"`
	VisualSigns        string  `json:"visual_signs"`
	OdorSigns          string  `json:"odor_signs"`
	Risk               string  `json:"risk"`
	Guideline          string  `json:"guideline"`
}

// NutritionMatch adalah hasil pencocokan satu nama bahan ke dataset,
// sudah diskalakan sesuai berat porsi (gram/100).
type NutritionMatch struct {
	Name      string  `json:"name"`
	MatchedTo string  `json:"matchedTo"`
	WeightG   float64 `json:"weightG"`
	Energy    float64 `json:"energy"`
	Protein   float64 `json:"protein"`
	Fat       float64 `json:"fat"`
	Carbs     float64 `json:"carbs"`
}
