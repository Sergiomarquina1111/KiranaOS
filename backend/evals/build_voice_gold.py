"""Builds and validates the 100-row Hinglish voice gold dataset against seeded catalog & customers."""

from __future__ import annotations

import json
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from seed.seed_shop import CUSTOMER_PROFILES, SKU_CATALOG  # noqa: E402

VALID_SKUS = {row[0] for row in SKU_CATALOG}
VALID_CUSTOMERS = {row[0] for row in CUSTOMER_PROFILES}

# 100 labeled utterances covering all 11 categories requested in Phase 2
RAW_GOLD_ROWS: list[dict] = [
    # --- Clean (14) ---
    {"id": "v001", "category": "clean", "utterance": "2 Parle-G, 1 Maggi", "items": [{"sku": "parle-g-200g", "qty": 2}, {"sku": "maggi-70g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v002", "category": "clean", "utterance": "1 Tata Salt and 2 Surf Excel", "items": [{"sku": "tata-salt-1kg", "qty": 1}, {"sku": "surf-excel-500g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v003", "category": "clean", "utterance": "3 Amul Milk and 1 Modern Bread", "items": [{"sku": "amul-milk-500ml", "qty": 3}, {"sku": "modern-bread-400g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v004", "category": "clean", "utterance": "1 Colgate 100g and 2 Dettol soap", "items": [{"sku": "colgate-100g", "qty": 1}, {"sku": "dettol-soap-125g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v005", "category": "clean", "utterance": "2 Kurkure and 2 Lays UPI", "items": [{"sku": "kurkure-masala-75g", "qty": 2}, {"sku": "lays-classic-50g", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v006", "category": "clean", "utterance": "1 Aashirvaad Atta 5kg and 1 Fortune Sunflower Oil GPay", "items": [{"sku": "aashirvaad-atta-5kg", "qty": 1}, {"sku": "fortune-oil-1l", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v007", "category": "clean", "utterance": "4 Bisleri water", "items": [{"sku": "bisleri-1l", "qty": 4}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v008", "category": "clean", "utterance": "1 Amul Butter and 1 Kissan Jam", "items": [{"sku": "amul-butter-100g", "qty": 1}, {"sku": "kissan-jam-200g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v009", "category": "clean", "utterance": "2 Oreo and 1 Bourbon", "items": [{"sku": "oreo-120g", "qty": 2}, {"sku": "bourbon-120g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v010", "category": "clean", "utterance": "1 Harpic and 1 Lizol PhonePe", "items": [{"sku": "harpic-500ml", "qty": 1}, {"sku": "lizol-500ml", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v011", "category": "clean", "utterance": "2 Haldiram Aloo Bhujia", "items": [{"sku": "haldiram-bhujia-200g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v012", "category": "clean", "utterance": "1 Nescafe coffee and 2 sugar", "items": [{"sku": "nescafe-classic-50g", "qty": 1}, {"sku": "sugar-1kg", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v013", "category": "clean", "utterance": "3 Good Day and 2 Marie Gold", "items": [{"sku": "good-day-100g", "qty": 3}, {"sku": "marie-gold-250g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v014", "category": "clean", "utterance": "1 Coca-Cola and 2 eggs tray Paytm", "items": [{"sku": "coca-cola-750ml", "qty": 1}, {"sku": "farm-eggs-6pc", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},

    # --- Spoken Hinglish numbers (12) ---
    {"id": "v015", "category": "spoken_numbers", "utterance": "paanch Parle-G, ek Maggi", "items": [{"sku": "parle-g-200g", "qty": 5}, {"sku": "maggi-70g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v016", "category": "spoken_numbers", "utterance": "teen Kurkure aur do Lays dena", "items": [{"sku": "kurkure-masala-75g", "qty": 3}, {"sku": "lays-classic-50g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v017", "category": "spoken_numbers", "utterance": "char Bisleri paani dena bhaiya", "items": [{"sku": "bisleri-1l", "qty": 4}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v018", "category": "spoken_numbers", "utterance": "saat Parle-G aur aath Maggi de do", "items": [{"sku": "parle-g-200g", "qty": 7}, {"sku": "maggi-70g", "qty": 8}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v019", "category": "spoken_numbers", "utterance": "das Maggi aur chhe Good Day UPI se", "items": [{"sku": "maggi-70g", "qty": 10}, {"sku": "good-day-100g", "qty": 6}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v020", "category": "spoken_numbers", "utterance": "nau Vim bar aur do Rin bar", "items": [{"sku": "vim-bar-200g", "qty": 9}, {"sku": "rin-bar-250g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v021", "category": "spoken_numbers", "utterance": "ek darjan Lifebuoy sabun de do", "items": [{"sku": "lifebuoy-125g", "qty": 12}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v022", "category": "spoken_numbers", "utterance": "do packet Toor Dal aur ek packet Tata namak", "items": [{"sku": "toor-dal-1kg", "qty": 2}, {"sku": "tata-salt-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v023", "category": "spoken_numbers", "utterance": "aadha kilo poha aur ek kilo chawal dena", "items": [{"sku": "poha-500g", "qty": 1}, {"sku": "basmati-rice-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v024", "category": "spoken_numbers", "utterance": "paanch kilo Aashirvaad atta aur do liter Fortune tel GPay", "items": [{"sku": "aashirvaad-atta-5kg", "qty": 1}, {"sku": "fortune-oil-1l", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v025", "category": "spoken_numbers", "utterance": "bees Parle-G ka carton aur ek Real mango juice", "items": [{"sku": "parle-g-200g", "qty": 20}, {"sku": "real-mango-1l", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v026", "category": "spoken_numbers", "utterance": "do tray anda aur teen packet Amul doodh", "items": [{"sku": "farm-eggs-6pc", "qty": 2}, {"sku": "amul-milk-500ml", "qty": 3}], "payment": "cash", "customer_id": None, "unknown_items": []},

    # --- Devanagari (10) ---
    {"id": "v027", "category": "devanagari", "utterance": "पांच पार्ले जी और एक मैगी दो", "items": [{"sku": "parle-g-200g", "qty": 5}, {"sku": "maggi-70g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v028", "category": "devanagari", "utterance": "दो टाटा नमक शर्मा जी के उधार लिख दो", "items": [{"sku": "tata-salt-1kg", "qty": 2}], "payment": "udhaar", "customer_id": "sharma-family", "unknown_items": []},
    {"id": "v029", "category": "devanagari", "utterance": "तीन अमूल दूध और एक ब्रेड यूपीआई", "items": [{"sku": "amul-milk-500ml", "qty": 3}, {"sku": "modern-bread-400g", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v030", "category": "devanagari", "utterance": "एक सर्फ एक्सेल और दो विम बार कैश", "items": [{"sku": "surf-excel-500g", "qty": 1}, {"sku": "vim-bar-200g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v031", "category": "devanagari", "utterance": "चार बिस्लेरी पानी देना", "items": [{"sku": "bisleri-1l", "qty": 4}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v032", "category": "devanagari", "utterance": "दो मैगी मसाला और एक हल्दी देना", "items": [{"sku": "maggi-masala-72g", "qty": 2}, {"sku": "everest-haldi-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v033", "category": "devanagari", "utterance": "पांच कुरकुरे गुप्ता आंटी के खाते में लिख दो", "items": [{"sku": "kurkure-masala-75g", "qty": 5}], "payment": "udhaar", "customer_id": "gupta-aunty", "unknown_items": []},
    {"id": "v034", "category": "devanagari", "utterance": "एक कोका कोला और दो लेज जीपे", "items": [{"sku": "coca-cola-750ml", "qty": 1}, {"sku": "lays-classic-50g", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v035", "category": "devanagari", "utterance": "दो अमूल बटर पाटिल जी के उधार", "items": [{"sku": "amul-butter-100g", "qty": 2}], "payment": "udhaar", "customer_id": "patil-nivas", "unknown_items": []},
    {"id": "v036", "category": "devanagari", "utterance": "तीन डिटॉल साबुन और एक कोलगेट", "items": [{"sku": "dettol-soap-125g", "qty": 3}, {"sku": "colgate-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},

    # --- Mixed script (8) ---
    {"id": "v037", "category": "mixed_script", "utterance": "2 Parle-G और एक Maggi dena", "items": [{"sku": "parle-g-200g", "qty": 2}, {"sku": "maggi-70g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v038", "category": "mixed_script", "utterance": "Sharma ji को दो Tata Salt udhaar likh do", "items": [{"sku": "tata-salt-1kg", "qty": 2}], "payment": "udhaar", "customer_id": "sharma-family", "unknown_items": []},
    {"id": "v039", "category": "mixed_script", "utterance": "एक Surf Excel aur 2 Vim bar PhonePe se", "items": [{"sku": "surf-excel-500g", "qty": 1}, {"sku": "vim-bar-200g", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v040", "category": "mixed_script", "utterance": "paanch गुड डे और एक Oreo cash", "items": [{"sku": "good-day-100g", "qty": 5}, {"sku": "oreo-120g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v041", "category": "mixed_script", "utterance": "Ravi ji ke khate me दो Coca-Cola likho", "items": [{"sku": "coca-cola-750ml", "qty": 2}], "payment": "udhaar", "customer_id": "ravi-kumar", "unknown_items": []},
    {"id": "v042", "category": "mixed_script", "utterance": "ek अमूल दूध और 1 Modern Bread", "items": [{"sku": "amul-milk-500ml", "qty": 1}, {"sku": "modern-bread-400g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v043", "category": "mixed_script", "utterance": "do किलो तोर दाल और एक Tata namak", "items": [{"sku": "toor-dal-1kg", "qty": 2}, {"sku": "tata-salt-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v044", "category": "mixed_script", "utterance": "teen Haldiram bhujia aur दो Bisleri UPI", "items": [{"sku": "haldiram-bhujia-200g", "qty": 3}, {"sku": "bisleri-1l", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},

    # --- Aliases & colloquial terms (11) ---
    {"id": "v045", "category": "aliases", "utterance": "do thaili doodh aur ek pav dena", "items": [{"sku": "amul-milk-500ml", "qty": 2}, {"sku": "modern-bread-400g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v046", "category": "aliases", "utterance": "ek bartan sabun aur ek sarson tel", "items": [{"sku": "vim-bar-200g", "qty": 1}, {"sku": "mustard-oil-1l", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v047", "category": "aliases", "utterance": "do packet chai patti aur ek kilo cheeni", "items": [{"sku": "tata-tea-250g", "qty": 2}, {"sku": "sugar-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v048", "category": "aliases", "utterance": "ek kilo chawal aur do kilo gehun atta PhonePe", "items": [{"sku": "basmati-rice-1kg", "qty": 1}, {"sku": "aashirvaad-atta-5kg", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v049", "category": "aliases", "utterance": "do packet namak aur ek fortune tel", "items": [{"sku": "tata-salt-1kg", "qty": 2}, {"sku": "fortune-oil-1l", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v050", "category": "aliases", "utterance": "ek shahad aur ek patanjali dant kanti", "items": [{"sku": "dabur-honey-250g", "qty": 1}, {"sku": "patanjali-dantkanti-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v051", "category": "aliases", "utterance": "do dettol sabun aur ek clinic plus shampoo", "items": [{"sku": "dettol-soap-125g", "qty": 2}, {"sku": "clinic-plus-175ml", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v052", "category": "aliases", "utterance": "ek lal mirch aur ek haldi powder", "items": [{"sku": "everest-mirchi-100g", "qty": 1}, {"sku": "everest-haldi-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v053", "category": "aliases", "utterance": "do arhar dal aur ek jeera", "items": [{"sku": "toor-dal-1kg", "qty": 2}, {"sku": "jeera-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v054", "category": "aliases", "utterance": "ek phenyl lizol aur ek harpic GPay", "items": [{"sku": "lizol-500ml", "qty": 1}, {"sku": "harpic-500ml", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v055", "category": "aliases", "utterance": "do rava suji aur ek besan dena", "items": [{"sku": "suji-500g", "qty": 2}, {"sku": "besan-500g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},

    # --- Corrections (9) ---
    {"id": "v056", "category": "corrections", "utterance": "teen Parle-G, nahi nahi do hi dena", "items": [{"sku": "parle-g-200g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v057", "category": "corrections", "utterance": "do Maggi, sorry ek hi Maggi aur ek Tata Salt", "items": [{"sku": "maggi-70g", "qty": 1}, {"sku": "tata-salt-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v058", "category": "corrections", "utterance": "paanch Lays, galti se bola, teen Lays do", "items": [{"sku": "lays-classic-50g", "qty": 3}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v059", "category": "corrections", "utterance": "cash nahi bhaiya upi kar raha hu, do Kurkure", "items": [{"sku": "kurkure-masala-75g", "qty": 2}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v060", "category": "corrections", "utterance": "Sharma ji nahi Gupta aunty ke udhaar me do Amul milk", "items": [{"sku": "amul-milk-500ml", "qty": 2}], "payment": "udhaar", "customer_id": "gupta-aunty", "unknown_items": []},
    {"id": "v061", "category": "corrections", "utterance": "ek Surf Excel nahi Ariel packet dena", "items": [{"sku": "ariel-500g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v062", "category": "corrections", "utterance": "char Oreo, nahi teen hi rakho", "items": [{"sku": "oreo-120g", "qty": 3}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v063", "category": "corrections", "utterance": "do Bisleri nahi paanch Bisleri dena", "items": [{"sku": "bisleri-1l", "qty": 5}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v064", "category": "corrections", "utterance": "udhaar nahi cash le lo, 2 Colgate", "items": [{"sku": "colgate-100g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},

    # --- Negations (7) ---
    {"id": "v065", "category": "negation", "utterance": "do Maggi aur ek Parle-G dena, Maggi mat dena", "items": [{"sku": "parle-g-200g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v066", "category": "negation", "utterance": "teen Kurkure, Lays nahi chahiye", "items": [{"sku": "kurkure-masala-75g", "qty": 3}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v067", "category": "negation", "utterance": "ek Tata Salt, sugar chhod do", "items": [{"sku": "tata-salt-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v068", "category": "negation", "utterance": "do Colgate, Dettol mat dena", "items": [{"sku": "colgate-100g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v069", "category": "negation", "utterance": "paanch Good Day aur ek Bourbon, Bourbon cancel", "items": [{"sku": "good-day-100g", "qty": 5}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v070", "category": "negation", "utterance": "ek Nescafe aur ek Jam, Jam hata do", "items": [{"sku": "nescafe-classic-50g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v071", "category": "negation", "utterance": "do Lifebuoy, Dove mat rakhna", "items": [{"sku": "lifebuoy-125g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": []},

    # --- Ambiguous / contextual phrasing (11) ---
    {"id": "v072", "category": "ambiguous", "utterance": "bhai woh chhota surf aur namak, Gupta aunty ko likh dena", "items": [{"sku": "surf-excel-500g", "qty": 1}, {"sku": "tata-salt-1kg", "qty": 1}], "payment": "udhaar", "customer_id": "gupta-aunty", "unknown_items": []},
    {"id": "v073", "category": "ambiguous", "utterance": "subah wala doodh aur bread bhej dena Patil ji ke khate me", "items": [{"sku": "amul-milk-500ml", "qty": 1}, {"sku": "modern-bread-400g", "qty": 1}], "payment": "udhaar", "customer_id": "patil-nivas", "unknown_items": []},
    {"id": "v074", "category": "ambiguous", "utterance": "kal jo chai patti aur cheeni li thi wahi do Sharma ji ke khate me", "items": [{"sku": "tata-tea-250g", "qty": 1}, {"sku": "sugar-1kg", "qty": 1}], "payment": "udhaar", "customer_id": "sharma-family", "unknown_items": []},
    {"id": "v075", "category": "ambiguous", "utterance": "kapde dhone wala surf aur bathroom ka harpic", "items": [{"sku": "surf-excel-500g", "qty": 1}, {"sku": "harpic-500ml", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v076", "category": "ambiguous", "utterance": "khana pakane ka sunflower tel aur haldi mirchi", "items": [{"sku": "fortune-oil-1l", "qty": 1}, {"sku": "everest-haldi-100g", "qty": 1}, {"sku": "everest-mirchi-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v077", "category": "ambiguous", "utterance": "bachhon ke liye chips aur cold drink dena", "items": [{"sku": "lays-classic-50g", "qty": 1}, {"sku": "coca-cola-750ml", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v078", "category": "ambiguous", "utterance": "nashte ke liye poha aur ande bhej do", "items": [{"sku": "poha-500g", "qty": 1}, {"sku": "farm-eggs-6pc", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v079", "category": "ambiguous", "utterance": "pooja ke liye shahad aur cow ghee dena online", "items": [{"sku": "dabur-honey-250g", "qty": 1}, {"sku": "amul-ghee-500ml", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v080", "category": "ambiguous", "utterance": "sabzi ke liye paneer aur garam masala", "items": [{"sku": "amul-paneer-200g", "qty": 1}, {"sku": "mdh-garam-masala-100g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v081", "category": "ambiguous", "utterance": "chai ke saath khane wala parle aur bhujia", "items": [{"sku": "parle-g-200g", "qty": 1}, {"sku": "haldiram-bhujia-200g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},
    {"id": "v082", "category": "ambiguous", "utterance": "bartan dhone ka vim aur haath dhone ka dettol", "items": [{"sku": "vim-bar-200g", "qty": 1}, {"sku": "dettol-soap-125g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": []},

    # --- Unknown items (8) ---
    {"id": "v083", "category": "unknown", "utterance": "do iPhone charger aur ek Parle-G", "items": [{"sku": "parle-g-200g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": ["iphone charger"]},
    {"id": "v084", "category": "unknown", "utterance": "ek Red Bull aur do Maggi", "items": [{"sku": "maggi-70g", "qty": 2}], "payment": "cash", "customer_id": None, "unknown_items": ["red bull"]},
    {"id": "v085", "category": "unknown", "utterance": "paanch dairy milk silk dena", "items": [], "payment": "cash", "customer_id": None, "unknown_items": ["dairy milk silk"]},
    {"id": "v086", "category": "unknown", "utterance": "ek HDMI cable aur ek Bisleri", "items": [{"sku": "bisleri-1l", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": ["hdmi cable"]},
    {"id": "v087", "category": "unknown", "utterance": "do Bluetooth earbuds aur ek Tata Salt", "items": [{"sku": "tata-salt-1kg", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": ["bluetooth earbuds"]},
    {"id": "v088", "category": "unknown", "utterance": "ek mobile cover dena", "items": [], "payment": "cash", "customer_id": None, "unknown_items": ["mobile cover"]},
    {"id": "v089", "category": "unknown", "utterance": "do paracetamol tablet aur ek Dettol", "items": [{"sku": "dettol-soap-125g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": ["paracetamol tablet"]},
    {"id": "v090", "category": "unknown", "utterance": "ek almond milk aur ek Dabur honey", "items": [{"sku": "dabur-honey-250g", "qty": 1}], "payment": "cash", "customer_id": None, "unknown_items": ["almond milk"]},

    # --- Udhaar / UPI / Multi-item customer attribution (10) ---
    {"id": "v091", "category": "udhaar_upi", "utterance": "paanch Parle-G, ek Maggi, Sharma ji ke udhaar me likh do", "items": [{"sku": "parle-g-200g", "qty": 5}, {"sku": "maggi-70g", "qty": 1}], "payment": "udhaar", "customer_id": "sharma-family", "unknown_items": []},
    {"id": "v092", "category": "udhaar_upi", "utterance": "Ashok tea stall ke khate me 3 Amul milk aur 2 sugar", "items": [{"sku": "amul-milk-500ml", "qty": 3}, {"sku": "sugar-1kg", "qty": 2}], "payment": "udhaar", "customer_id": "ashok-tea-stall", "unknown_items": []},
    {"id": "v093", "category": "udhaar_upi", "utterance": "Khan bakery pe 4 Amul butter aur 3 Modern bread udhar", "items": [{"sku": "amul-butter-100g", "qty": 4}, {"sku": "modern-bread-400g", "qty": 3}], "payment": "udhaar", "customer_id": "khan-bakery", "unknown_items": []},
    {"id": "v094", "category": "udhaar_upi", "utterance": "Deshmukh hostel ke liye 10 Maggi aur 5 Parle-G likho", "items": [{"sku": "maggi-70g", "qty": 10}, {"sku": "parle-g-200g", "qty": 5}], "payment": "udhaar", "customer_id": "deshmukh-hostel", "unknown_items": []},
    {"id": "v095", "category": "udhaar_upi", "utterance": "Vikram auto ke naam 2 Coca-Cola aur 2 Kurkure likhna", "items": [{"sku": "coca-cola-750ml", "qty": 2}, {"sku": "kurkure-masala-75g", "qty": 2}], "payment": "udhaar", "customer_id": "vikram-auto", "unknown_items": []},
    {"id": "v096", "category": "udhaar_upi", "utterance": "Joshi uncle ne 1 Basmati rice aur 1 Toor dal GPay kiya", "items": [{"sku": "basmati-rice-1kg", "qty": 1}, {"sku": "toor-dal-1kg", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v097", "category": "udhaar_upi", "utterance": "Pooja didi PhonePe se 2 Dove aur 1 Clinic Plus", "items": [{"sku": "dove-100g", "qty": 2}, {"sku": "clinic-plus-175ml", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
    {"id": "v098", "category": "udhaar_upi", "utterance": "Meena ji 1 Kissan ketchup aur 1 Amul paneer baad me dengi", "items": [{"sku": "kissan-ketchup-200g", "qty": 1}, {"sku": "amul-paneer-200g", "qty": 1}], "payment": "udhaar", "customer_id": "meena-verma", "unknown_items": []},
    {"id": "v099", "category": "udhaar_upi", "utterance": "Ramesh electrician ke khate me 2 Vim bar aur 1 Lifebuoy", "items": [{"sku": "vim-bar-200g", "qty": 2}, {"sku": "lifebuoy-125g", "qty": 1}], "payment": "udhaar", "customer_id": "ramesh-electrician", "unknown_items": []},
    {"id": "v100", "category": "udhaar_upi", "utterance": "Sunita tailor 1 suji aur 1 besan Paytm se", "items": [{"sku": "suji-500g", "qty": 1}, {"sku": "besan-500g", "qty": 1}], "payment": "upi", "customer_id": None, "unknown_items": []},
]


def build_and_write_gold(output_path: pathlib.Path, seed: int = 42) -> list[dict]:
    assert len(RAW_GOLD_ROWS) == 100, f"Expected 100 rows, got {len(RAW_GOLD_ROWS)}"
    for row in RAW_GOLD_ROWS:
        for item in row["items"]:
            assert item["sku"] in VALID_SKUS, f"Invalid SKU {item['sku']} in {row['id']}"
            assert item["qty"] >= 1
        if row["customer_id"] is not None:
            assert row["customer_id"] in VALID_CUSTOMERS, f"Invalid customer {row['customer_id']} in {row['id']}"

    indices = list(range(len(RAW_GOLD_ROWS)))
    random.Random(seed).shuffle(indices)
    dev_indices = set(indices[:60])

    rows_out: list[dict] = []
    for idx, row in enumerate(RAW_GOLD_ROWS):
        rows_out.append({
            **row,
            "split": "dev" if idx in dev_indices else "test",
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        for row in rows_out:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return rows_out


if __name__ == "__main__":
    out = pathlib.Path(__file__).resolve().parent / "voice_gold.jsonl"
    rows = build_and_write_gold(out)
    dev_n = sum(1 for r in rows if r["split"] == "dev")
    test_n = sum(1 for r in rows if r["split"] == "test")
    print(f"Wrote {len(rows)} rows to {out} (dev={dev_n}, test={test_n})")
