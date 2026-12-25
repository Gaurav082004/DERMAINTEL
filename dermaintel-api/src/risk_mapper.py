"""
DERMAINTEL risk tiers and recommendation content.

Risk scores are mapped to the configured tiers. Recommendation content is
maintained as shared condition baselines plus risk-specific additions and is
flattened into the existing list-of-strings API response.
"""

import logging
from typing import Dict, List, Tuple

from config import TIER_LOW_MAX, TIER_MEDIUM_MAX

logger = logging.getLogger(__name__)

_TIER_LOW = "Low"
_TIER_MEDIUM = "Medium"
_TIER_HIGH = "High"

_SECTION_LABELS: Tuple[Tuple[str, str], ...] = (
    ("morning_routine", "Morning"),
    ("evening_routine", "Evening"),
    ("product_categories", "Products"),
    ("home_care", "Home care"),
    ("avoid", "Avoid"),
    ("lifestyle", "Lifestyle"),
    ("consult_dermatologist", "When to consult"),
)

_BASELINE_FIRST_SECTIONS = {
    "morning_routine",
    "evening_routine",
    "consult_dermatologist",
}

_FALLBACK_RECOMMENDATIONS = [
    "This result could not be matched to a recommendation set. "
    "Please seek evaluation from a qualified healthcare professional."
]


def score_to_tier(score: float) -> str:
    """Map a continuous risk score to its configured human-readable tier."""
    if score <= TIER_LOW_MAX:
        return _TIER_LOW
    if score <= TIER_MEDIUM_MAX:
        return _TIER_MEDIUM
    return _TIER_HIGH


_BASELINE_RECOMMENDATIONS: Dict[str, Dict[str, List[str]]] = {
    "Acne": {
        "morning_routine": [
            "Wash your face with lukewarm water and a gentle cleanser using only your fingertips, then pat dry with a clean, soft towel.",
            "Apply a thin layer of lightweight, non-comedogenic moisturizer, even if your skin feels oily.",
            "Finish with a broad-spectrum, non-comedogenic sunscreen of SPF 30 or higher on exposed skin, and reapply every 2 hours when outdoors.",
        ],
        "evening_routine": [
            "Remove makeup and sunscreen completely before bed, then wash with your gentle cleanser.",
            "Apply your lightweight moisturizer to clean, dry skin.",
        ],
        "product_categories": [
            "Cleanser: mild, non-abrasive, alcohol-free face wash suited to oily or combination skin (or sensitive skin if yours stings or peels).",
            "Moisturizer: light, oil-free gel or lotion labeled non-comedogenic.",
            "Sun protection: broad-spectrum SPF 30+ sunscreen with a light, non-greasy, non-comedogenic texture.",
            "Makeup and hair products: choose oil-free or non-comedogenic options.",
        ],
        "home_care": [
            "Change your pillowcase at least twice a week and use a clean face towel.",
            "Wash your face gently after heavy sweating and change out of sweaty clothes soon after exercise.",
            "Clean items that press against your face, such as your phone screen, glasses, helmet lining and masks.",
            "Keep oily hair and hair products away from your face, and shampoo regularly.",
        ],
        "avoid": [
            "Do not squeeze, pick or pop pimples, as this can lead to marks and scars.",
            "Do not use harsh scrubs, cleansing brushes, rough cloths or astringent toners.",
            "Do not apply toothpaste, lemon juice, baking soda, essential oils or other unverified DIY remedies.",
            "Do not sleep with makeup on or use heavy, greasy creams and oils on acne-prone areas.",
        ],
        "lifestyle": [
            "Aim for a regular sleep schedule (most adults need about 7 to 9 hours).",
            "Use manageable stress-reduction habits such as walking, stretching or slow breathing.",
            "Eat balanced meals. Do not cut out whole food groups on the basis of online advice.",
        ],
        "consult_dermatologist": [
            "Seek care promptly for painful, deep lumps or nodules, rapidly spreading breakouts, or scarring.",
            "Seek urgent care if a sudden severe breakout comes with fever or joint pain, or if the face becomes hot, swollen or very painful.",
            "See a doctor if acne is affecting your mood, confidence or daily life.",
        ],
    },
    "Eczema": {
        "morning_routine": [
            "Rinse or gently wash only where needed, using lukewarm water and a mild, fragrance-free cleanser; pat skin until just damp.",
            "Apply a thick, fragrance-free moisturizing cream or ointment to damp skin, paying attention to dry areas.",
            "Protect exposed skin outdoors with clothing and shade, plus a fragrance-free sunscreen of SPF 30+ made for sensitive skin.",
        ],
        "evening_routine": [
            "Take one short (about 5 to 10 minutes) lukewarm bath or shower a day when you need to wash.",
            "Use cleanser mainly on areas that need it, avoid scrubbing, and pat dry instead of rubbing.",
            "Apply moisturizer all over within a few minutes of bathing.",
        ],
        "product_categories": [
            "Cleanser: mild, soap-free, fragrance-free wash or cleansing bar.",
            "Moisturizer: fragrance-free thick cream or plain ointment, which usually holds moisture better than a thin lotion.",
            "Laundry: fragrance-free, dye-free detergent without fabric softener.",
            "Clothing: soft, loose, breathable fabrics such as cotton.",
        ],
        "home_care": [
            "Moisturize whenever skin feels dry or itchy, and after washing your hands.",
            "Keep nails short and smooth. When itchy, press or pat the area or apply a cool, clean, damp cloth instead of scratching.",
            "Wash new clothes before wearing them and remove scratchy tags.",
            "Wear protective gloves for wet work and cleaning, with cotton liners if your hands sweat.",
        ],
        "avoid": [
            "Avoid fragranced products. Choose 'fragrance-free', not just 'unscented', which may contain masking fragrance.",
            "Avoid harsh soaps, alcohol-based products, scrubs, loofahs and very hot water.",
            "Do not apply vinegar, bleach, lemon, essential oils, herbal pastes or other home mixtures to your skin.",
            "Avoid wool and rough or tight fabrics next to irritated skin.",
        ],
        "lifestyle": [
            "Keep your room comfortably cool and avoid overheating; rinse off sweat gently and re-moisturize.",
            "Support regular sleep and manage stress, both of which can affect itching.",
            "Do not remove foods from your diet to control eczema without medical advice.",
        ],
        "consult_dermatologist": [
            "Seek urgent care the same day for clusters of painful blisters or punched-out sores, especially with fever or near the eyes.",
            "Seek prompt care for signs of infection: oozing, yellow crusts, pus, increasing warmth, swelling or pain, or feeling unwell.",
            "See a doctor if itching disturbs sleep or daily activities, or the rash is widespread. Infants and young children should be assessed by a doctor.",
        ],
    },
    "Alopecia": {
        "morning_routine": [
            "Detangle gently with a wide-tooth comb, starting at the ends and working upward.",
            "Choose a loose style that does not pull on the roots or hairline.",
            "Protect exposed or thinning scalp with a comfortable hat or scarf, or a broad-spectrum SPF 30+ sunscreen.",
        ],
        "evening_routine": [
            "Release clips, ties and accessories and let your scalp rest overnight.",
            "Wash as often as your scalp needs, using a mild shampoo on the scalp and conditioner on the lengths; massage lightly with fingertips, not nails.",
            "Pat or squeeze hair dry with a soft towel; avoid sleeping with tightly tied or very wet hair.",
        ],
        "product_categories": [
            "Shampoo: mild, gentle shampoo suited to your scalp type.",
            "Conditioner: lightweight moisturizing conditioner to reduce tangling and breakage (it does not regrow hair).",
            "Tools: wide-tooth comb, soft brush and snag-free fabric hair ties.",
            "Sun protection: breathable hat or scarf, or a light broad-spectrum SPF 30+ sunscreen for exposed scalp.",
        ],
        "home_care": [
            "Use low heat, or air-dry when possible.",
            "Keep combs, brushes and pillowcases clean, and do not share combs, caps or towels.",
            "Ask your barber or stylist to handle hair gently and avoid tension.",
        ],
        "avoid": [
            "Avoid tight ponytails, buns, braids, cornrows, extensions or weaves that pull.",
            "Avoid aggressive brushing, hard scalp scrubbing, frequent high heat and hot-oil treatments.",
            "Do not apply onion juice, garlic, essential oils or other irritating home remedies to the scalp.",
            "Do not rely on shampoos, oils or creams that promise hair regrowth.",
        ],
        "lifestyle": [
            "Eat regular balanced meals with protein, fruit and vegetables; avoid crash diets.",
            "Support regular sleep and stress management.",
            "If hair loss affects your confidence, hats, scarves or a gentle change of style are fine; talk to someone you trust.",
        ],
        "consult_dermatologist": [
            "Any ongoing or unexplained hair loss is best assessed by a dermatologist, because the right care depends on the cause.",
            "Seek prompt care for sudden or patchy loss, loss of eyebrows or eyelashes, or heavy shedding.",
            "Seek prompt care if the scalp is painful, burning, very itchy, red, scaly, blistered, oozing or looks smooth and shiny like a scar.",
            "A child with hair loss or a scaly scalp patch should be seen by a doctor promptly.",
        ],
    },
}


_TIER_RECOMMENDATIONS: Dict[Tuple[str, str], Dict[str, List[str]]] = {
    ("Acne", _TIER_LOW): {
        "morning_routine": [
            "Keep the routine short (cleanser, moisturizer, sunscreen) so you can follow it every day.",
        ],
        "evening_routine": [
            "One gentle wash in the evening is enough; do not add extra washes to try to prevent pimples.",
        ],
        "product_categories": [
            "Keep to three core products. There is no need to add masks, toners or exfoliating products.",
        ],
        "home_care": [
            "Once a week, wash makeup brushes and sponges and wipe down hair accessories that touch your forehead.",
        ],
        "avoid": [
            "Avoid switching products often when your current ones suit your skin.",
        ],
        "lifestyle": [
            "Notice whether breakouts follow particular habits, such as sports gear, hair products or missed sleep, and adjust one habit at a time.",
        ],
        "consult_dermatologist": [
            "Arrange a routine visit if breakouts keep returning or have not improved after about 8 weeks of consistent care.",
        ],
    },
    ("Acne", _TIER_MEDIUM): {
        "morning_routine": [
            "Follow the same steps in the same order every morning for at least 6 to 8 weeks before judging the results.",
            "Check the labels of sunscreen and makeup, and replace any that are not labeled non-comedogenic.",
        ],
        "evening_routine": [
            "Cleanse every evening without exception, including late nights; keep a clean towel and cleanser ready.",
            "Take one photo a week in the same light to track changes instead of checking the mirror repeatedly.",
        ],
        "product_categories": [
            "If you wear makeup daily, add a gentle, non-comedogenic makeup remover.",
            "Introduce only one new product at a time and allow at least 2 weeks before adding another.",
        ],
        "home_care": [
            "Keep a simple weekly log of breakouts, new products, sweating, sleep, stress and, for women, menstrual cycle timing.",
            "Change pillowcases every 2 to 3 days if your skin or hair is oily.",
        ],
        "avoid": [
            "Avoid resting your chin or cheeks on your hands, and avoid tight headbands or straps over breakout areas.",
        ],
        "lifestyle": [
            "Set a fixed bedtime and plan a short daily break for stress relief.",
            "If a particular food seems linked to flare-ups, record it and discuss it with a professional rather than starting a strict diet.",
        ],
        "consult_dermatologist": [
            "Book a dermatologist appointment if there is no clear improvement after 4 to 6 weeks, or sooner if breakouts increase, hurt or leave dark marks.",
            "Take your log, weekly photos and product list to the appointment.",
        ],
    },
    ("Acne", _TIER_HIGH): {
        "morning_routine": [
            "Use only your plainest, already tolerated cleanser, moisturizer and sunscreen; if a product stings or burns, stop using it.",
        ],
        "evening_routine": [
            "Keep the evening routine to cleanser and moisturizer only. Do not add new actives, masks or peels.",
        ],
        "product_categories": [
            "Pause cosmetic exfoliants, peels, pore strips and non-essential makeup until a professional has assessed your skin.",
            "Do not buy new or stronger products because of your risk score.",
        ],
        "home_care": [
            "Check your skin once a day in good light and note new painful spots, swelling or marks; photograph changes.",
            "For comfort, you may hold a clean, cool, damp cloth on a sore area for a few minutes without pressing or rubbing.",
        ],
        "avoid": [
            "Avoid facials, extractions, steaming and salon procedures until a dermatologist says they are suitable.",
        ],
        "lifestyle": [
            "If breakouts are causing distress or making you avoid people, tell someone you trust and mention it to your doctor.",
        ],
        "consult_dermatologist": [
            "Book a dermatologist appointment now, ideally within the next 1 to 2 weeks; do not wait to see whether home care works.",
            "If a doctor has already prescribed treatment, keep following their instructions and report any irritation to them.",
        ],
    },
    ("Eczema", _TIER_LOW): {
        "morning_routine": [
            "Make moisturizing part of getting dressed, even on days when your skin looks calm.",
        ],
        "evening_routine": [
            "Keep a consistent bath-then-moisturize habit so dryness is prevented before it starts.",
        ],
        "product_categories": [
            "Keep a small fragrance-free moisturizer at your desk or in your bag.",
        ],
        "home_care": [
            "Adjust for the season: use a richer cream in dry or cold weather and breathable layers in heat and humidity.",
        ],
        "avoid": [
            "Check labels on shampoo, body wash and cosmetics before buying; these also touch your skin.",
        ],
        "lifestyle": [
            "Learn your personal triggers, such as sweat, dust, certain fabrics or cleaning products.",
        ],
        "consult_dermatologist": [
            "Arrange a routine visit if dry, itchy patches keep returning or do not settle within 2 to 3 weeks of gentle care.",
        ],
    },
    ("Eczema", _TIER_MEDIUM): {
        "morning_routine": [
            "Moisturize at set times, at least morning and night, and check the areas that usually flare.",
        ],
        "evening_routine": [
            "After bathing, apply a generous second layer to the driest patches and wear soft cotton sleepwear.",
        ],
        "product_categories": [
            "Carry a travel-size plain ointment or cream and gentle hand cleanser for use away from home.",
            "Try any new fragrance-free product on a small area of unaffected skin for several days first; stop if it reacts.",
        ],
        "home_care": [
            "Keep a daily flare diary: itch from 0 to 10, affected areas, sleep, sweat, stress and anything new that touched your skin.",
            "Review the diary weekly and reduce one suspected irritant at a time.",
        ],
        "avoid": [
            "Avoid swimming, dusty work or heavy sweating without rinsing and moisturizing soon afterwards, especially during a flare.",
        ],
        "lifestyle": [
            "Change bed linen weekly and keep the bedroom clean and well ventilated.",
        ],
        "consult_dermatologist": [
            "Book a dermatologist appointment if there is no improvement after 1 to 2 weeks, or if flares are frequent, spreading or interrupting sleep.",
            "Take your flare diary and the products you use (or photos of their labels).",
        ],
    },
    ("Eczema", _TIER_HIGH): {
        "morning_routine": [
            "Use only products you already know your skin tolerates, and keep washing of affected areas to the minimum needed.",
        ],
        "evening_routine": [
            "Keep bathing brief and lukewarm, use cleanser only where necessary, and moisturize immediately. Do not add bath additives.",
        ],
        "product_categories": [
            "Simplify to one plain cleanser and one plain ointment or cream. Do not trial new products during a bad flare.",
            "If sunscreen stings irritated skin, rely on covering clothing and shade until you have asked a professional.",
        ],
        "home_care": [
            "Check affected areas morning and evening for spreading, broken skin or signs of infection; photograph changes.",
            "Cover itchy areas with soft clothing to limit scratching, particularly at night.",
        ],
        "avoid": [
            "Avoid waxing, shaving, perfume, henna or cosmetic treatments on or near affected skin.",
            "Avoid close contact with anyone who has an active cold sore.",
        ],
        "lifestyle": [
            "Reduce avoidable exposure to heat, sweating and cleaning chemicals until the skin settles; ask for help with wet chores if possible.",
        ],
        "consult_dermatologist": [
            "Book a dermatologist appointment as soon as possible, ideally within a few days; do not wait through a home-care trial.",
            "Continue any treatment a doctor has already prescribed and tell them if it is not helping or causes a reaction.",
        ],
    },
    ("Alopecia", _TIER_LOW): {
        "morning_routine": [
            "Vary your parting and style from day to day so the same hairs are not always under tension.",
        ],
        "evening_routine": [
            "Keep a simple, regular wash routine that suits your hair type; there is no need to add special treatments.",
        ],
        "product_categories": [
            "A basic mild shampoo and conditioner are enough; you do not need 'anti-hair-fall' kits.",
        ],
        "home_care": [
            "Once a month, take photos of your parting, hairline and crown in the same light to spot changes early.",
        ],
        "avoid": [
            "Limit chemical straightening, perming and frequent coloring.",
        ],
        "lifestyle": [
            "Think about recent changes such as illness, childbirth, major stress or weight loss, and mention them to a doctor if shedding starts.",
        ],
        "consult_dermatologist": [
            "Arrange a routine visit if thinning is noticeable, your parting widens, or shedding continues for more than a few weeks.",
        ],
    },
    ("Alopecia", _TIER_MEDIUM): {
        "morning_routine": [
            "Check the hairline, parting and crown while styling, and keep styles consistently tension-free.",
        ],
        "evening_routine": [
            "After washing, look for new scaling, redness or smooth patches and note them.",
        ],
        "product_categories": [
            "Consider a satin or other smooth pillowcase to reduce friction and breakage.",
        ],
        "home_care": [
            "Take photos every 2 weeks and keep a note of shedding, scalp symptoms, recent illness, diet changes and family history of hair loss.",
        ],
        "avoid": [
            "Pause chemical treatments, bleaching and hot styling tools while you are monitoring changes.",
        ],
        "lifestyle": [
            "Avoid restrictive dieting and discuss any major appetite, weight or health change with a doctor.",
        ],
        "consult_dermatologist": [
            "Book a dermatologist appointment within the next few weeks, sooner if patches appear or shedding increases.",
            "Take your photos and notes. The dermatologist may suggest tests to look for a cause.",
        ],
    },
    ("Alopecia", _TIER_HIGH): {
        "morning_routine": [
            "Handle hair as little as possible; wear it loose or very gently secured, and always protect exposed scalp outdoors.",
        ],
        "evening_routine": [
            "Use only your already tolerated mild shampoo and conditioner; stop any product that stings or irritates.",
        ],
        "product_categories": [
            "Do not buy new tonics, serums, oils or devices because of your risk score.",
        ],
        "home_care": [
            "Check the scalp every few days for enlarging patches, redness, scaling, pain or sores; photograph changes without repeatedly touching the area.",
        ],
        "avoid": [
            "Stop chemical processing, heat styling, extensions and vigorous massage until you have been assessed.",
        ],
        "lifestyle": [
            "Seek emotional support if hair loss is causing worry, low mood or avoidance of usual activities.",
        ],
        "consult_dermatologist": [
            "Book a dermatologist appointment now, ideally within 1 to 2 weeks. Early assessment matters because some types of hair loss can become permanent.",
            "Continue any treatment already prescribed by a doctor and discuss concerns with them.",
        ],
    },
}


_HEALTHY_RECOMMENDATIONS: Dict[str, List[str]] = {
    "morning_routine": [
        "Wash with a gentle cleanser, or rinse with lukewarm water if your skin is dry.",
        "Apply a light moisturizer suited to your skin type.",
        "Apply broad-spectrum SPF 30+ sunscreen to exposed skin, and reapply every 2 hours outdoors and after swimming or heavy sweating.",
    ],
    "evening_routine": [
        "Remove makeup, sunscreen and the day's dirt with a gentle cleanser.",
        "Apply moisturizer to the face and any dry body areas.",
    ],
    "product_categories": [
        "Cleanser: mild, non-stripping face and body cleanser.",
        "Moisturizer: gel or light lotion for oily skin; cream for dry skin; fragrance-free for sensitive skin.",
        "Sun protection: broad-spectrum, water-resistant SPF 30+ sunscreen and SPF lip balm.",
        "Hair care: a mild shampoo and conditioner suited to your hair and scalp type.",
    ],
    "home_care": [
        "Use lukewarm water and keep showers reasonably short.",
        "Keep towels, pillowcases and makeup tools clean.",
        "Seek shade in strong sun and use hats, sunglasses and covering clothing.",
        "Once a month, look over your skin, including scalp, back, soles and nails, using a mirror or a helper.",
    ],
    "avoid": [
        "Avoid sunburn and tanning beds.",
        "Avoid harsh scrubbing, frequent product switching and adding products just to follow trends.",
        "Do not apply lemon juice, toothpaste, baking soda or other unverified remedies.",
    ],
    "lifestyle": [
        "Keep regular sleep, physical activity and balanced meals.",
        "Drink water according to thirst, climate and activity.",
        "Avoid smoking and tobacco.",
        "Build sun protection into daily habits, for example by keeping sunscreen near your keys or bag.",
    ],
    "consult_dermatologist": [
        "See a dermatologist for a new or changing mole or spot (asymmetry, irregular border, several colors, growing size or any change).",
        "See a doctor for a sore that does not heal, a spot that bleeds, or a dark streak under a nail that is new or changing.",
        "See a doctor for a rash, itching, breakouts or hair loss that persists or worries you, whatever the app result says.",
        "Consider a routine skin check if you have many moles or a family history of skin cancer.",
    ],
}


def _flatten_sections(sections: Dict[str, List[str]]) -> List[str]:
    return [
        f"{label}: {recommendation}"
        for section_key, label in _SECTION_LABELS
        for recommendation in sections.get(section_key, [])
    ]


def get_recommendations(disease: str, tier: str) -> List[str]:
    """
    Return the complete flat recommendation list for a condition and tier.

    Healthy is handled before tier lookup because its risk score is fixed at
    zero. Unknown conditions and invalid tiers return neutral evaluation
    guidance rather than silently selecting another condition or tier.
    """
    if disease == "Healthy":
        return _flatten_sections(_HEALTHY_RECOMMENDATIONS)

    if disease not in _BASELINE_RECOMMENDATIONS:
        logger.warning(
            "No recommendations found for condition=%r; returning neutral fallback.",
            disease,
        )
        return list(_FALLBACK_RECOMMENDATIONS)

    tier_recommendations = _TIER_RECOMMENDATIONS.get((disease, tier))
    if tier_recommendations is None:
        logger.warning(
            "No recommendations found for condition=%r, risk_tier=%r; "
            "returning neutral fallback.",
            disease,
            tier,
        )
        return list(_FALLBACK_RECOMMENDATIONS)

    baseline = _BASELINE_RECOMMENDATIONS[disease]
    combined: Dict[str, List[str]] = {}
    for section_key, _ in _SECTION_LABELS:
        shared_items = baseline[section_key]
        tier_items = tier_recommendations[section_key]
        if section_key in _BASELINE_FIRST_SECTIONS:
            combined[section_key] = shared_items + tier_items
        else:
            combined[section_key] = tier_items + shared_items

    return _flatten_sections(combined)
