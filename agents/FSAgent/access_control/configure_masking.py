import json
import logging
import os

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"), override=True)
os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_API_KEY"].strip()

from .alias_generation import assign_aliases, validate_aliases
from .configure_tables import get_all_clients, get_name_variants

logger = logging.getLogger("fsagent")

UNIQUE_CLIENTS = sorted(get_all_clients())
NAME_VARIANTS = get_name_variants()

_GENERATED_ALIASES_PATH = os.path.join(os.path.dirname(__file__), "generated_client_aliases.json")


def _load_generated_aliases():
    if os.path.exists(_GENERATED_ALIASES_PATH):
        with open(_GENERATED_ALIASES_PATH, "r") as f:
            return json.load(f)
    return {}


_STATIC_CLIENT_ALIAS = {
    "AdLib Media": "SilentFalcon",
    "Amazon": "AzureBaker",
    "AmpAgency": "GraniteBridge",
    "Anchor Trading": "SwiftOtter",
    "Anoki": "CrimsonTailor",
    "Apartment SEO": "CopperLantern",
    "Attain": "CleverBadger",
    "Audacy": "AmberMiner",
    "Audience Town": "VelvetHarbor",
    "Axonet": "BoldLynx",
    "Bitly": "VioletPilot",
    "BlockThrough": "MarbleSummit",
    "Bonneville": "QuietHeron",
    "BridgeCorp": "ScarletFarmer",
    "Browsi": "CedarComet",
    "Business Insider": "MightyBison",
    "Captify": "CobaltMason",
    "Carlton One": "WillowBeacon",
    "Chewy": "NimbleCobra",
    "Chicory": "EmeraldCobbler",
    "Chubbies": "MapleCompass",
    "Common Good": "FierceRaven",
    "CosBar": "IvorySailor",
    "Cox Automotive": "BirchSextant",
    "Cox Communication": "GentleFox",
    "Criteo": "SlateHunter",
    "CyberRisk Alliance": "AspenRudder",
    "DAX US": "SlyHawk",
    "DanAds": "LavenderSmith",
    "Dealer": "JuniperMast",
    "Diamond Sports Group": "RapidBeaver",
    "Directv": "IndigoWeaver",
    "Dish Purchasing Corporation": "CactusKeel",
    "Disney": "LuckyMongoose",
    "DoorDash": "MaroonCarpenter",
    "Entravision Communications": "PrairieHull",
    "Expedia": "WildTiger",
    "Fanatics Inc.": "TealChef",
    "Forbes": "TundraDeck",
    "Gameloft": "SharpPuma",
    "Good Karma Brands": "CoralPlumber",
    "Goodway Group": "DeltaBow",
    "Gopuff": "CalmOwl",
    "GumGum": "UmberGardener",
    "Hashtag Labs": "RidgeStern",
    "Hashtag Paid": "LoyalMarlin",
    "Hero Digital": "OnyxScribe",
    "Hootsuite": "ValleyAnchor",
    "Hopper": "CuriousGazelle",
    "Infillion/ Gimbal": "SiennaDiver",
    "Inmar": "MeadowTurret",
    "Jamloop": "VividFerret",
    "Jewelers of America": "CyanTrader",
    "LG Ads": "GlacierRampart",
    "MLB": "StormyJackal",
    "Madhive": "MagentaRanger",
    "Magnite": "VolcanoBastion",
    "Majesty Ventures": "SturdyIbis",
    "Marathon Data": "BeigeClerk",
    "Match2One": "ReefCitadel",
    "MediaPlus": "CunningStallion",
    "Mercurius": "OchreWarden",
    "MiQ": "LagoonFortress",
    "Microsoft": "PlayfulViper",
    "Miller Advertising": "RubyButcher",
    "Mozilla": "CoveOutpost",
    "Nativo": "RadiantEgret",
    "Netflix": "BronzeFisher",
    "Netsertive": "FjordLighthouse",
    "New York Times": "FrostyWombat",
    "NextRoll": "SilverHerder",
    "Nextdoor": "MesaPinnacle",
    "Nexxen": "BlazingKestrel",
    "Niantic": "CharcoalVintner",
    "Northstar Travel": "ButteSpire",
    "Paramount": "HiddenDolphin",
    "Pinterest": "PewterBroker",
    "Reach PLC": "PlateauGrotto",
    "Ribeye": "GoldenMantis",
    "Rithum": "TurquoisePainter",
    "Roblox": "SavannaCavern",
    "Rockbot": "FeralCoyote",
    "Samba TV": "SaffronArcher",
    "Samsung India": "OasisHollow",
    "Samsung USA": "JollyWeasel",
    "Scribd": "MauveSurveyor",
    "Seedtag": "DuneThicket",
    "Sports Innovation": "WaryOsprey",
    "Spotify": "RustCartographer",
    "Star Observer": "MarshBramble",
    "StitcherAds": "TranquilCougar",
    "Strategus": "AmethystMiller",
    "StreamVantage": "CanyonNebula",
    "Swiftly": "BriskAntelope",
    "TIME": "SepiaTinker",
    "TLDR Media": "EmberQuartz",
    "TVIQ": "RestlessPeregrine",
    "Techy Scouts": "ChartreuseFletcher",
    "The Advertising Council": "ThunderHorizon",
    "The Athletic": "VigilantNarwhal",
    "The Financial Times": "PeriwinkleCooper",
    "The Kite Factory": "MeteorOrbit",
    "The Washington Post": "SolemnTapir",
    "Thirdwave Systems": "VermilionFalconer",
    "TimeOut (US)": "FrostPalisade",
    "TimeOut (US/UK)": "ZealousSalamander",
    "Townsquare Interactive": "ChestnutFerryman",
    "Townsquare Media": "AuroraVale",
    "TribuneMedia-Nexstar": "SteadyWolverine",
    "Uni Express": "BurgundyShepherd",
    "Vevo": "CinderVault",
    "Viant": "MerryOcelot",
    "VideoAmp": "TangerineForager",
    "WPP Media": "BasaltCairn",
    "WTWH Media": "GrimCaribou",
    "Warner Music Group": "ObsidianTrapper",
    "Waymark": "LichenFord",
    "WestPoint": "RowdyBobcat",
    "Wpromote": "AlabasterForester",
    "Xaxis": "TalusReach",
    "eAccountable": "PlacidErmine",
    "inMarket": "MarigoldCartwright",
}

_LIVE_CLIENTS = [client for client in UNIQUE_CLIENTS if client != "ALL CLIENTS NO RESTRICTIONS"]
_SEED_ALIASES = {**_STATIC_CLIENT_ALIAS, **_load_generated_aliases()}

CLIENT_ALIAS = assign_aliases(_LIVE_CLIENTS, _SEED_ALIASES)
validate_aliases(_LIVE_CLIENTS, CLIENT_ALIAS)

NEWLY_ALIASED_CLIENTS = sorted(
    client for client, alias in CLIENT_ALIAS.items() if _SEED_ALIASES.get(client) != alias
)
logger.info(f"NEWLY_ALIASED_CLIENTS : {NEWLY_ALIASED_CLIENTS}")