"""Canned output for DEMO_MODE (no AWS). NOT generated from the user's recording."""

TRANSCRIPT = (
    "Aaj hum gajar ka halwa banayenge. Pehle gajar ko achhe se kaddukas kar lo, ek kilo. "
    "Ab kadhai mein thoda sa ghee daalo, bas itna, aur gajar daal do. "
    "Isko aise bhoonte raho jab tak gajar ka kachcha smell chala na jaye aur woh sikud ke chamakdar na dikhne lage. "
    "Ab doodh daalo, ek litre, aur dheemi aanch par pakne do. "
    "Jab doodh lagbhag sukh jaye aur halwa kadhai ko chhodne lage, tab chini daalo, thodi si, swad ke hisaab se. "
    "Ant mein ilaichi powder aur kaju-badam daal do. Garma garam parosiye."
)

RECIPE = {
    "name": "Dadi's Gajar Ka Halwa",
    "description": "Slow-cooked carrot halwa the way dadi makes it: glossy, fragrant and rich with milk.",
    "region": "North India",
    "category": "Dessert",
    "time": "60 min",
    "level": "Medium",
    "emoji": "🥕",
    "serves": "4-5 people",
    "ingredients": [
        {"item": "carrots (gajar), grated (kaddukas)", "amount": "1 kg", "note": "use red, juicy carrots", "confidence": "high"},
        {"item": "ghee", "amount": "3 tbsp", "note": "dadi said “bas itna” while showing a spoonful", "confidence": "medium"},
        {"item": "full-fat milk (doodh)", "amount": "1 litre", "note": "", "confidence": "high"},
        {"item": "sugar (chini)", "amount": "1/2 cup", "note": "“thodi si, swad ke hisaab se”: adjust to taste", "confidence": "low"},
        {"item": "cardamom powder (ilaichi)", "amount": "1/2 tsp", "note": "", "confidence": "medium"},
        {"item": "cashews and almonds (kaju-badam)", "amount": "a small handful", "note": "chopped", "confidence": "medium"},
    ],
    "steps": [
        {"instruction": "Wash, peel and grate the carrots (kaddukas).", "cue": "", "timestamp_sec": 6, "time_estimate": "10 min", "confidence": "high"},
        {"instruction": "Heat the ghee in a heavy-bottomed pan (kadhai) and add the grated carrots.", "cue": "ghee should be melted and shimmering, not smoking", "timestamp_sec": 18, "time_estimate": "2 min", "confidence": "medium"},
        {"instruction": "Stir-fry (bhoonna) on medium heat, stirring often.", "cue": "keep going until the raw carrot smell is gone and the carrots shrink and look glossy. Only then add the milk.", "timestamp_sec": 27, "time_estimate": "10-12 min", "confidence": "high"},
        {"instruction": "Pour in the milk and cook on low heat, stirring now and then.", "cue": "it should bubble gently, never boil hard", "timestamp_sec": 41, "time_estimate": "25-30 min", "confidence": "high"},
        {"instruction": "When the milk has almost dried up and the halwa starts leaving the sides of the pan, add the sugar.", "cue": "halwa pulls away from the pan and looks thick and moist, not watery", "timestamp_sec": 55, "time_estimate": "5 min", "confidence": "medium"},
        {"instruction": "Cook until the sugar melts and the halwa turns shiny again, then stir in cardamom and nuts. Serve hot.", "cue": "shiny, ghee visible at the edges", "timestamp_sec": 68, "time_estimate": "5 min", "confidence": "medium"},
    ],
    "dadi_tips": [
        "Never add the milk before the carrots have shrunk and lost their raw smell.",
        "Keep the heat low once the milk goes in. Patience makes it creamy.",
    ],
    "uncertain": [
        "Amount of ghee: dadi gestured with her hand while saying “bas itna”. Please verify.",
        "Amount of sugar: she said “thodi si” and “swad ke hisaab se”, so taste and adjust.",
    ],
}
