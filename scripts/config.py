from pathlib import Path
import os


class Paths:
    """Store project paths."""

    def __init__(self) -> None:
        self.project  = Path(__file__).resolve().parent.parent
        self.raw_data = self.project / "raw_data"
        self.output   = self.project / "output"
        self.scripts  = self.project / "scripts"


class APIConfig:
    """Census Bureau International Trade API configuration."""

    def __init__(self) -> None:
        self.key = os.getenv("CENSUS_API_KEY")
        if not self.key:
            raise ValueError("CENSUS_API_KEY is not set in the environment.")

        self.base_url = "https://api.census.gov/data/timeseries/intltrade"
        self.timeout  = 120
        self.sleep    = 0.2
        self.retries  = 3
        self.backoff  = 1.5
        self.years    = list(range(2020, 2026))
        self.flows    = ("export", "import")


class States:
    """US state configurations."""

    def __init__(self) -> None:
        self.all_states = {
            "Alabama": "AL",
            "Alaska": "AK",
            "Arizona": "AZ",
            "Arkansas": "AR",
            "California": "CA",
            "Colorado": "CO",
            "Connecticut": "CT",
            "Delaware": "DE",
            "District of Columbia": "DC",
            "Florida": "FL",
            "Georgia": "GA",
            "Hawaii": "HI",
            "Idaho": "ID",
            "Illinois": "IL",
            "Indiana": "IN",
            "Iowa": "IA",
            "Kansas": "KS",
            "Kentucky": "KY",
            "Louisiana": "LA",
            "Maine": "ME",
            "Maryland": "MD",
            "Massachusetts": "MA",
            "Michigan": "MI",
            "Minnesota": "MN",
            "Mississippi": "MS",
            "Missouri": "MO",
            "Montana": "MT",
            "Nebraska": "NE",
            "Nevada": "NV",
            "New Hampshire": "NH",
            "New Jersey": "NJ",
            "New Mexico": "NM",
            "New York": "NY",
            "North Carolina": "NC",
            "North Dakota": "ND",
            "Ohio": "OH",
            "Oklahoma": "OK",
            "Oregon": "OR",
            "Pennsylvania": "PA",
            "Rhode Island": "RI",
            "South Carolina": "SC",
            "South Dakota": "SD",
            "Tennessee": "TN",
            "Texas": "TX",
            "Utah": "UT",
            "Vermont": "VT",
            "Virginia": "VA",
            "Washington": "WA",
            "West Virginia": "WV",
            "Wisconsin": "WI",
            "Wyoming": "WY",
            "Puerto Rico": "PR",
            "U.S. Virgin Islands": "VI",
            "Unidentified": "XX",
        }

        self.priority = [
            "Georgia", "Massachusetts", "Texas", "Missouri",
            "California", "Florida", "New Jersey", "New York",
            "Pennsylvania", "Washington",
        ]

        self._validate()

    def _validate(self) -> None:
        codes = list(self.all_states.values())
        if len(codes) != len(set(codes)):
            raise ValueError("Duplicate state codes found in States.all_states")


class CensusAfricaRegion:
    """
    Official Census Africa grouping, normalized to match API country labels.
    Matching is case-insensitive and whitespace-normalized.
    """

    def __init__(self) -> None:
        raw_members = {
            "Algeria", "Angola", "Benin", "Botswana",
            "British Indian Ocean Territories",
            "Burkina Faso", "Burundi", "Cameroon", "Cabo Verde",
            "Central African Republic", "Chad", "Comoros", "Congo",
            "Democratic Republic of the Congo", "Cote d'Ivoire",
            "Djibouti", "Egypt", "Equatorial Guinea", "Eritrea", "Eswatini",
            "Ethiopia", "French Southern and Antarctic Lands",
            "Gabon", "Gambia", "Ghana", "Guinea", "Guinea-Bissau",
            "Kenya", "Lesotho", "Liberia", "Libya", "Madagascar",
            "Malawi", "Mali", "Mauritania", "Mauritius", "Mayotte",
            "Morocco", "Mozambique", "Namibia", "Niger", "Nigeria",
            "Reunion", "Rwanda", "Sao Tome and Principe", "Senegal",
            "Seychelles", "Sierra Leone", "Somalia", "South Africa",
            "South Sudan", "St. Helena", "Sudan", "Tanzania",
            "Togo", "Tunisia", "Uganda", "Western Sahara",
            "Zambia", "Zimbabwe",
        }

        self.member_names = {self._clean(x) for x in raw_members}

        self.api_aliases = {
            self._clean("Cape Verde"):                           self._clean("Cabo Verde"),
            self._clean("Cabo Verde"):                           self._clean("Cabo Verde"),

            self._clean("Swaziland"):                            self._clean("Eswatini"),
            self._clean("Eswatini"):                             self._clean("Eswatini"),

            self._clean("Congo (Brazzaville)"):                  self._clean("Congo"),
            self._clean("Republic of the Congo"):                self._clean("Congo"),
            self._clean("Congo"):                                self._clean("Congo"),

            self._clean("Congo (Kinshasa)"):                     self._clean("Democratic Republic of the Congo"),
            self._clean("Democratic Republic of Congo"):         self._clean("Democratic Republic of the Congo"),
            self._clean("Democratic Republic of the Congo"):     self._clean("Democratic Republic of the Congo"),

            self._clean("Ivory Coast"):                          self._clean("Cote d'Ivoire"),
            self._clean("Côte d'Ivoire"):                        self._clean("Cote d'Ivoire"),
            self._clean("Cote d'Ivoire"):                        self._clean("Cote d'Ivoire"),

            self._clean("Sao Tome & Principe"):                  self._clean("Sao Tome and Principe"),
            self._clean("Sao Tome and Principe"):                self._clean("Sao Tome and Principe"),

            self._clean("British Indian Ocean Territory"):        self._clean("British Indian Ocean Territories"),
            self._clean("British Indian Ocean Territories"):      self._clean("British Indian Ocean Territories"),

            self._clean("French Southern Territories"):          self._clean("French Southern and Antarctic Lands"),
            self._clean("French Southern and Antarctic Lands"):  self._clean("French Southern and Antarctic Lands"),

            self._clean("St Helena"):                            self._clean("St. Helena"),
            self._clean("Saint Helena"):                         self._clean("St. Helena"),
            self._clean("St. Helena"):                           self._clean("St. Helena"),
        }

    def _clean(self, name: str) -> str:
        return " ".join(str(name).strip().upper().split())

    def normalize_name(self, name: str) -> str:
        clean = self._clean(name)
        return self.api_aliases.get(clean, clean)

    def is_member(self, name: str) -> bool:
        return self.normalize_name(name) in self.member_names
