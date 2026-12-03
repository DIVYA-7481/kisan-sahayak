export const ENTITY_LABELS = [
  { value: "CROP", key: "1", hi: "फसल", en: "Crop" },
  { value: "DISEASE", key: "2", hi: "रोग / कीट", en: "Disease / pest" },
  { value: "SYMPTOM", key: "3", hi: "लक्षण", en: "Symptom" },
  { value: "PLANT_PART", key: "4", hi: "पौधे का भाग", en: "Plant part" },
  { value: "PESTICIDE", key: "5", hi: "कीटनाशक", en: "Pesticide" },
  { value: "FERTILIZER", key: "6", hi: "उर्वरक", en: "Fertiliser" },
  { value: "LOCATION", key: "7", hi: "स्थान", en: "Location" },
  { value: "DOSAGE", key: "8", hi: "मात्रा", en: "Dosage" },
];

export const LABEL_STYLES = {
  CROP: "border-brand-300 bg-brand-100 text-brand-950 dark:border-brand-700 dark:bg-brand-900/60 dark:text-brand-100",
  DISEASE: "border-red-300 bg-red-100 text-red-950 dark:border-red-800 dark:bg-red-950/70 dark:text-red-100",
  SYMPTOM: "border-harvest-300 bg-harvest-100 text-harvest-950 dark:border-harvest-700 dark:bg-harvest-950/70 dark:text-harvest-100",
  PLANT_PART: "border-sky-300 bg-sky-100 text-sky-950 dark:border-sky-800 dark:bg-sky-950/70 dark:text-sky-100",
  PESTICIDE: "border-violet-300 bg-violet-100 text-violet-950 dark:border-violet-800 dark:bg-violet-950/70 dark:text-violet-100",
  FERTILIZER: "border-earth-300 bg-earth-100 text-earth-950 dark:border-earth-700 dark:bg-earth-950/70 dark:text-earth-100",
  LOCATION: "border-teal-300 bg-teal-100 text-teal-950 dark:border-teal-800 dark:bg-teal-950/70 dark:text-teal-100",
  DOSAGE: "border-rose-300 bg-rose-100 text-rose-950 dark:border-rose-800 dark:bg-rose-950/70 dark:text-rose-100",
};

export const LABEL_DOT = {
  CROP: "bg-brand-500",
  DISEASE: "bg-red-500",
  SYMPTOM: "bg-harvest-500",
  PLANT_PART: "bg-sky-500",
  PESTICIDE: "bg-violet-500",
  FERTILIZER: "bg-earth-500",
  LOCATION: "bg-teal-500",
  DOSAGE: "bg-rose-500",
};

export const labelName = (value, lang) => ENTITY_LABELS.find((item) => item.value === value)?.[lang] ?? value;
