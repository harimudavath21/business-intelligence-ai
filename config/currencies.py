"""Country-to-currency mapping and formatting utilities."""

from __future__ import annotations

COUNTRY_TO_CURRENCY: dict[str, str] = {
    "India": "INR",
    "United States": "USD",
    "United Kingdom": "GBP",
    "United Arab Emirates": "AED",
    "Singapore": "SGD",
    "Canada": "CAD",
    "Australia": "AUD",
    "Germany": "EUR",
    "France": "EUR",
    "Italy": "EUR",
    "Spain": "EUR",
    "Netherlands": "EUR",
    "Ireland": "EUR",
    "Japan": "JPY",
    "South Korea": "KRW",
    "Saudi Arabia": "SAR",
    "Brazil": "BRL",
    "Mexico": "MXN",
    "South Africa": "ZAR",
    "Switzerland": "CHF",
    "Indonesia": "IDR",
    "Malaysia": "MYR",
    "Thailand": "THB",
    "Philippines": "PHP",
    "Bangladesh": "BDT",
    "Pakistan": "PKR",
    "Sri Lanka": "LKR",
    "New Zealand": "NZD",
    "Nigeria": "NGN",
    "Kenya": "KES",
}

CURRENCY_SYMBOLS: dict[str, str] = {
    "INR": "₹",
    "USD": "$",
    "GBP": "£",
    "EUR": "€",
    "AED": "AED ",
    "SGD": "S$",
    "CAD": "C$",
    "AUD": "A$",
    "JPY": "¥",
    "KRW": "₩",
    "SAR": "SAR ",
    "BRL": "R$",
    "MXN": "MX$",
    "ZAR": "R",
    "CHF": "CHF ",
    "IDR": "Rp",
    "MYR": "RM",
    "THB": "฿",
    "PHP": "₱",
    "BDT": "৳",
    "PKR": "₨",
    "LKR": "Rs ",
    "NZD": "NZ$",
    "NGN": "₦",
    "KES": "KSh ",
}

SUPPORTED_COUNTRIES: list[str] = list(COUNTRY_TO_CURRENCY.keys())
SUPPORTED_CURRENCIES: list[str] = sorted(CURRENCY_SYMBOLS.keys())

_LOCATION_HINTS: list[tuple[tuple[str, ...], str]] = [
    (
        (
            "india",
            "mumbai",
            "delhi",
            "bengaluru",
            "bangalore",
            "hyderabad",
            "chennai",
            "kolkata",
            "pune",
            "ahmedabad",
            "jaipur",
            "surat",
            "kochi",
            "noida",
            "gurgaon",
            "gurugram",
        ),
        "INR",
    ),
    (("united kingdom", "uk", "london", "manchester", "birmingham", "scotland"), "GBP"),
    (("uae", "united arab emirates", "dubai", "abu dhabi"), "AED"),
    (("singapore",), "SGD"),
    (("canada", "toronto", "vancouver", "montreal", "ottawa"), "CAD"),
    (("australia", "sydney", "melbourne", "brisbane", "perth"), "AUD"),
    (
        (
            "germany",
            "berlin",
            "munich",
            "france",
            "paris",
            "spain",
            "madrid",
            "italy",
            "rome",
            "milan",
            "netherlands",
            "amsterdam",
            "ireland",
            "dublin",
            "europe",
        ),
        "EUR",
    ),
    (("japan", "tokyo", "osaka"), "JPY"),
    (("south korea", "seoul"), "KRW"),
    (("saudi", "riyadh", "jeddah"), "SAR"),
    (("brazil", "sao paulo", "rio"), "BRL"),
    (("mexico",), "MXN"),
    (("south africa", "cape town", "johannesburg"), "ZAR"),
    (("switzerland", "zurich", "geneva"), "CHF"),
    (("indonesia", "jakarta", "bali"), "IDR"),
    (("malaysia", "kuala lumpur"), "MYR"),
    (("thailand", "bangkok"), "THB"),
    (("philippines", "manila"), "PHP"),
    (("bangladesh", "dhaka"), "BDT"),
    (("pakistan", "karachi", "lahore", "islamabad"), "PKR"),
    (("sri lanka", "colombo"), "LKR"),
    (("new zealand", "auckland", "wellington"), "NZD"),
    (("nigeria", "lagos", "abuja"), "NGN"),
    (("kenya", "nairobi"), "KES"),
    (("united states", "usa", "us,", "austin", "new york", "california", "texas", "chicago"), "USD"),
]


def get_currency_symbol(currency_code: str | None) -> str:
    """Return display currency symbol for an ISO currency code."""
    if not currency_code:
        return "$"
    return CURRENCY_SYMBOLS.get(currency_code.strip().upper(), "$")


def resolve_currency(
    country: str | None = None,
    location: str | None = None,
    explicit_currency: str | None = None,
) -> str:
    """Resolve ISO currency code from country, location hints, or explicit currency."""
    if country:
        cleaned = country.strip()
        if cleaned in COUNTRY_TO_CURRENCY:
            return COUNTRY_TO_CURRENCY[cleaned]
        for key, code in COUNTRY_TO_CURRENCY.items():
            if key.lower() == cleaned.lower():
                return code

    if location:
        loc_lower = location.strip().lower()
        for keywords, code in _LOCATION_HINTS:
            if any(kw in loc_lower for kw in keywords):
                return code

    if explicit_currency and explicit_currency.strip().upper() in CURRENCY_SYMBOLS:
        return explicit_currency.strip().upper()

    return "USD"
