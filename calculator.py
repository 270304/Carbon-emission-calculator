"""Emission factors and calculation logic.

IMPORTANT: the factors below are indicative, India-oriented estimates meant to
get the app working. Before publishing, verify each one against a primary
source (e.g. CEA CO2 Baseline Database for grid electricity, IPCC / DEFRA /
published Indian studies for transport and food) and update FACTOR_NOTES.

Structure: FACTORS[category][activity] = (unit, kg CO2e per unit)
"""

FACTORS = {
    "Transport": {
        "Petrol car": ("km", 0.17),
        "Diesel car": ("km", 0.19),
        "Two-wheeler": ("km", 0.04),
        "Auto-rickshaw (CNG)": ("km", 0.09),
        "Bus": ("km", 0.05),
        "Metro / local train": ("km", 0.03),
        "Domestic flight": ("km", 0.15),
        "Cycle / walk": ("km", 0.0),
    },
    "Food": {
        "Vegan meal": ("meal", 0.5),
        "Vegetarian meal": ("meal", 0.9),
        "Egg-based meal": ("meal", 1.2),
        "Chicken meal": ("meal", 1.8),
        "Fish meal": ("meal", 1.7),
        "Mutton / beef meal": ("meal", 6.0),
    },
    "Home energy": {
        "Electricity": ("kWh", 0.71),
        "LPG": ("kg", 2.98),
        "PNG (piped gas)": ("scm", 2.0),
    },
}

FACTOR_NOTES = "Indicative values; verify against primary sources before publishing."


def compute(category: str, activity: str, quantity: float) -> float:
    """Return kg CO2e for an activity: quantity x emission factor."""
    _unit, factor = FACTORS[category][activity]
    return round(quantity * factor, 3)
