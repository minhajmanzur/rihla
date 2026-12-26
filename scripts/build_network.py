"""Writes data/network.json. Stop positions are approximate, to within a few hundred metres.

Intercity routes, fares and trip counts come from published operator timetables as read in November and
December 2026 (RTA, SRTA, RAKTA, Ajman Transport, Abu Dhabi Mobility, Etihad Rail). Dubai city bus times
are from one departure per route, read on 26 December 2026, and stop at network stations only. Running times marked
"estimate" below were not published, so they are our own guesses.
"""
import json
from pathlib import Path

# id: (name, lat, lon, fare zone, extra names)
STOPS = {
 "jubail": ("Al Jubail Bus Station", 25.3504, 55.3817, 0, ["sharjah", "al jubail", "jubail", "sharjah bus station", "rolla"]),
 "muwaileh": ("Muwaileh Bus Terminal", 25.3050, 55.4550, 0, ["muwaileh", "muwailih"]),
 "abudhabi": ("Abu Dhabi Central Bus Station", 24.4706, 54.3766, 0, ["abu dhabi", "abu dhabi bus station", "abu dhabi main bus station", "al wahda bus station"]),
 "centrepoint": ("Centrepoint", 25.2301, 55.3914, 5, ["rashidiya"]),
 "emirates": ("Emirates", 25.2410, 55.3657, 5, ["emirates station"]),
 "t3": ("Airport Terminal 3", 25.2447, 55.3593, 5, ["terminal 3", "dubai airport", "dxb"]),
 "t1": ("Airport Terminal 1", 25.2484, 55.3525, 5, ["terminal 1"]),
 "ggico": ("Al Garhoud", 25.2495, 55.3400, 5, ["ggico", "garhoud"]),
 "dcc": ("Deira City Centre", 25.2546, 55.3304, 5, ["city centre deira", "city center deira", "deira city center"]),
 "rigga": ("Al Rigga", 25.2634, 55.3241, 5, ["rigga"]),
 "union": ("Union", 25.2663, 55.3118, 5, ["union square", "union station", "deira"]),
 "burjuman": ("BurJuman", 25.2547, 55.3043, 6, ["bur juman"]),
 "adcb": ("ADCB", 25.2444, 55.2981, 6, ["karama", "al karama"]),
 "max": ("Max", 25.2336, 55.2922, 6, ["al jafiliya", "jafiliya", "max station"]),
 "wtc": ("World Trade Centre", 25.2249, 55.2851, 6, ["trade centre", "world trade center"]),
 "towers": ("Emirates Towers", 25.2172, 55.2797, 6, ["museum of the future"]),
 "difc": ("Financial Centre", 25.2111, 55.2755, 6, ["difc", "financial center"]),
 "burjkhalifa": ("Burj Khalifa/Dubai Mall Metro", 25.2014, 55.2696, 6, ["burj khalifa station", "dubai mall metro"]),
 "dubaimall": ("Dubai Mall", 25.1972, 55.2790, 6, ["the dubai mall", "burj khalifa", "dubai fountain", "downtown dubai", "downtown"]),
 "businessbay": ("Business Bay", 25.1913, 55.2605, 6, []),
 "garmin": ("Garmin", 25.1556, 55.2285, 2, ["onpassive", "al safa", "noor bank"]),
 "equiti": ("Equiti", 25.1265, 55.2076, 2, ["umm al sheif"]),
 "moe": ("Mall of the Emirates", 25.1211, 55.2003, 2, ["ski dubai", "emirates mall"]),
 "insurancemarket": ("InsuranceMarket", 25.1148, 55.1909, 2, ["insurance market", "mashreq", "al barsha", "barsha"]),
 "internetcity": ("Dubai Internet City", 25.1022, 55.1739, 2, ["internet city", "media city"]),
 "fardan": ("Al Fardan Exchange", 25.0889, 55.1582, 2, ["al fardan", "al khail", "nakheel dubai"]),
 "sobha": ("Sobha Realty", 25.0800, 55.1476, 2, ["dubai marina", "marina"]),
 "dmcc": ("DMCC", 25.0708, 55.1386, 2, ["jlt", "jumeirah lakes towers"]),
 "nationalpaints": ("National Paints", 25.0579, 55.1274, 2, ["jabal ali", "jebel ali"]),
 "ibnbattuta": ("Ibn Battuta", 25.0447, 55.1172, 1, ["ibn battuta mall", "ibn battuta bus station"]),
 "energy": ("Energy", 25.0263, 55.1013, 1, ["energy station"]),
 "danube": ("Danube", 25.0013, 55.0957, 1, ["danube station"]),
 "lifepharmacy": ("Life Pharmacy", 24.9776, 55.0911, 1, ["uae exchange", "life pharmacy metro"]),
 "gardens": ("The Gardens", 25.0435, 55.1350, 1, ["gardens"]),
 "discovery": ("Discovery Gardens", 25.0353, 55.1454, 1, []),
 "furjan": ("Al Furjan", 25.0305, 55.1522, 1, ["furjan"]),
 "jge": ("Jumeirah Golf Estates", 25.0178, 55.1633, 1, ["golf estates"]),
 "dip": ("Dubai Investment Park", 25.0052, 55.1557, 1, ["dubai investments park", "dip"]),
 "expo": ("Expo 2020", 24.9635, 55.1461, 1, ["expo city", "expo"]),
 "etisalat": ("e& (Etisalat)", 25.2548, 55.4010, 5, ["etisalat", "etisalat by e&", "e&", "etisalat bus station"]),
 "qusais": ("Al Qusais", 25.2625, 55.3880, 5, ["qusais"]),
 "freezone": ("Dubai Airport Free Zone", 25.2693, 55.3747, 5, ["airport free zone", "dafza"]),
 "nahda": ("Al Nahda", 25.2733, 55.3693, 5, ["al nahda dubai", "nahda"]),
 "stadium": ("Stadium", 25.2777, 55.3614, 5, ["stadium bus station"]),
 "qiyadah": ("Al Qiyadah", 25.2776, 55.3527, 5, ["qiyadah"]),
 "abuhail": ("Abu Hail", 25.2754, 55.3464, 5, ["abu hail station"]),
 "abubaker": ("Abu Baker Al Siddique", 25.2706, 55.3326, 5, ["abu baker"]),
 "salahdin": ("Salah Al Din", 25.2703, 55.3205, 5, []),
 "baniyas": ("Baniyas Square", 25.2692, 55.3076, 5, ["baniyas"]),
 "goldsouq": ("Gold Souq", 25.2716, 55.3012, 5, ["the gold souk", "gold souk"]),
 "alras": ("Al Ras", 25.2687, 55.2936, 5, ["ras"]),
 "ghubaiba": ("Al Ghubaiba", 25.2654, 55.2890, 6, ["ghubaiba", "al ghubaiba bus station"]),
 "sharafdg": ("Sharaf DG", 25.2582, 55.2975, 6, ["al fahidi", "fahidi", "bur dubai", "meena bazaar"]),
 "oudmetha": ("Oud Metha", 25.2437, 55.3160, 6, []),
 "healthcare": ("Dubai Healthcare City", 25.2309, 55.3228, 6, ["healthcare city"]),
 "jadaf": ("Al Jadaf", 25.2254, 55.3339, 6, ["jaddaf"]),
 "creek": ("Creek", 25.2189, 55.3390, 6, ["creek station"]),
 # Dubai bus stations
 "jafiliyabus": ("Al Jafiliya Bus Station", 25.2327, 55.2924, 6, []),
 "karamabus": ("Al Karama Bus Station", 25.2378, 55.3030, 6, []),
 "oudmethabus": ("Oud Metha Bus Station", 25.2445, 55.3132, 6, []),
 "satwabus": ("Al Satwa Bus Station", 25.2285, 55.2745, 6, ["satwa", "al satwa"]),
 # Other emirates
 "ajman": ("Al Musalla Bus Station, Ajman", 25.4114, 55.4461, 0, ["ajman", "ajman bus station", "al musalla", "al musalla bus station", "al musallah bus station", "musalla"]),
 "rak": ("RAK Bus Station, Al Dhait", 25.7352, 55.8895, 0, ["ras al khaimah", "ras al khaima", "ras al-khaimah", "rak", "r a k", "rak bus station", "ras al khaimah bus station", "al dhait"]),
 "nakheelrak": ("Al Nakheel Bus Station, RAK", 25.7966, 55.9706, 0, ["al nakheel", "nakheel", "al nakheel bus station"]),
 "fujairah": ("Fujairah Bus Station", 25.1216, 56.2940, 0, ["fujairah"]),
 "alain": ("Al Ain Bus Station", 24.2192, 55.7716, 0, ["al ain", "al ain central bus station"]),
}
def rail(*cities):
    """The ways people name a train station, so "Abu Dhabi" alone still means the bus station."""
    return [f.format(c) for c in cities for f in ("{} train station", "{} train", "{} railway station", "{} railway", "{} rail station",
            "{} etihad rail station", "{} etihad rail", "etihad rail {}", "etihad rail station {}", "etihad rail station in {}")]
STOPS |= {
 "dxbrail": ("Dubai Etihad Rail Station", 25.0171, 55.1678, 0, ["etihad rail", "etihad rail station", "al yalayis", "al yalayis station", "dubai al yalayis station", *rail("dubai")]),
 "adrail": ("Abu Dhabi Etihad Rail Station", 24.3339, 54.5297, 0, ["mohamed bin zayed city", "mohammed bin zayed city", "mbz city", *rail("abu dhabi", "mohamed bin zayed city")]),
 "fujrail": ("Fujairah Etihad Rail Station", 25.1683, 56.3456, 0, ["al hilal city", *rail("fujairah", "al hilal city")]),
 "dhaidrail": ("Al Dhaid Etihad Rail Station", 25.2880, 55.8810, 0, ["al dhaid", "dhaid", *rail("al dhaid", "dhaid")]),
 "mzayedrail": ("Madinat Zayed Etihad Rail Station", 23.6520, 53.7040, 0, ["madinat zayed", "zayed city", *rail("madinat zayed")]),
 "liwarail": ("Liwa Etihad Rail Station", 23.1330, 53.7700, 0, ["liwa", *rail("liwa")]),
}
APPROX = {"dhaidrail", "mzayedrail", "liwarail"}      # town position only: too rough to offer a walk
RAIL = {k for k in STOPS if k.endswith("rail")}
AREAS = {"Sharjah": ["jubail", "muwaileh", "dhaidrail"], "Ajman": ["ajman"], "Ras Al Khaimah": ["rak", "nakheelrak"],
         "Fujairah": ["fujairah", "fujrail"], "Abu Dhabi": ["abudhabi", "adrail", "alain", "mzayedrail", "liwarail"]}
AREA_OF = {s: a for a, ids in AREAS.items() for s in ids}
TRUNK = "centrepoint emirates t3 t1 ggico dcc rigga union burjuman adcb max wtc towers difc burjkhalifa businessbay garmin equiti moe insurancemarket internetcity fardan sobha dmcc nationalpaints".split()
GREEN = "etisalat qusais freezone nahda stadium qiyadah abuhail abubaker salahdin union baniyas goldsouq alras ghubaiba sharafdg burjuman oudmetha healthcare jadaf creek".split()

def line(id, name, mode, stops, headway, speed, fare=None, minutes=None, towards=None, **more):
    return dict(id=id, name=name, mode=mode, stops=stops, headway=headway, kmh=speed, flat_fare=fare,
                minutes=minutes, towards=towards or [stops[0], stops[-1]], **more)

def rare(id, name, mode, stops, trips, fare, minutes, wait=30, **more):
    """A service with few departures. People plan around its timetable, so the wait is capped and a warning is given instead."""
    return line(id, name, mode, stops, round(18 * 60 / trips), 0, fare, minutes, trips=trips, wait=wait, **more)

def city(id, headway, **times):
    """A Dubai city bus. times: stop -> minutes from the first stop. The same is assumed both ways."""
    return line(id, id, "bus", list(times), headway, 0, times=list(times.values()))

def train(id, stops, trips, pairs, extra=""):
    """pairs: "from|to" -> [minutes, lowest Comfort fare]. The same both ways."""
    return rare(id, "Etihad Rail", "rail", stops, trips, None, None, 20, pairs=pairs,
                note=f"Etihad Rail runs about {trips} times a day on this route. Book ahead and arrive 20 minutes early. "
                     f"The fare shown is the lowest Comfort fare and can be much higher.{extra}")


LINES = [
 line("RED-E", "Red Line", "metro", TRUNK + ["gardens", "discovery", "furjan", "jge", "dip", "expo"], 8, 42),
 line("RED-I", "Red Line", "metro", TRUNK + ["ibnbattuta", "energy", "danube", "lifepharmacy"], 8, 42),
 line("GREEN", "Green Line", "metro", GREEN, 7, 34),
 line("E303", "E303", "bus", ["jubail", "union"], 15, 0, 12, 45),
 line("E306", "E306", "bus", ["jubail", "ghubaiba"], 15, 0, 12, 50),
 line("E307", "E307", "bus", ["jubail", "dcc"], 20, 0, 12, 45),
 line("E307A", "E307A", "bus", ["jubail", "abuhail"], 20, 0, 12, 35),
 line("E308", "E308", "bus", ["jubail", "stadium"], 25, 0, 12, 35),
 line("E315", "E315", "bus", ["muwaileh", "etisalat"], 25, 0, 12, 40),
 line("E101", "E101", "bus", ["ibnbattuta", "abudhabi"], 20, 0, 25, 105),
 line("E100", "E100", "bus", ["ghubaiba", "abudhabi"], 28, 0, 30, 130),
 rare("E201", "E201", "bus", ["ghubaiba", "alain"], 20, 30, 135),
 line("E400", "E400", "bus", ["union", "ajman"], 20, 0, 15, 58),
 rare("E411", "E411", "bus", ["etisalat", "ajman"], 16, 15, 51),
 rare("E700", "E700", "bus", ["etisalat", "fujairah"], 10, 30, 119),
 line("112", "112", "bus", ["jubail", "ajman"], 30, 0, 6, 35),                          # minutes: estimate
 line("117", "117", "bus", ["jubail", "abudhabi"], 45, 0, [33, 30], 160),
 rare("116", "116", "bus", ["jubail", "fujairah"], 17, 30, 145, oneway=True),
 rare("115", "115", "bus", ["jubail", "rak"], 17, 30, 120, oneway=True),
 rare("RAK-SHJ", "RAKTA Sharjah", "bus", ["rak", "jubail"], 15, 27, 110, oneway=True),    # minutes: estimate
 rare("RAK-DXB", "RAKTA Dubai", "bus", ["rak", "union"], 19, [27, 30], 110),
 rare("RAK-AJM", "RAKTA Ajman", "bus", ["rak", "ajman"], 10, [20, 25], 80),               # minutes: estimate
 rare("RAK-AUH", "RAKTA Abu Dhabi", "bus", ["rak", "abudhabi"], 3, [50, 35], 180),        # minutes: estimate
 rare("RAK-ORANGE", "RAK Orange Line", "bus", ["rak", "nakheelrak"], 20, 8, 30),
 rare("AJM-AUH", "Ajman to Abu Dhabi", "bus", ["ajman", "abudhabi"], 4, 35, 180,          # minutes: estimate
      note="The bus between Ajman and Abu Dhabi runs about 4 times a day from Ajman and twice a day from Abu Dhabi, so check the departure times."),
 rare("CX90", "CX90", "bus", ["abudhabi", "alain"], 21, 30, 150),
 line("MR1", "MR1", "bus", ["abudhabi", "adrail"], 30, 0, 3.5, 50,                        # fare and headway: estimate
      note="The MR1 runs in the daytime only, from about 6:30 am to 5:20 pm from the bus station."),
 train("ER-DXB", ["adrail", "dxbrail"], 5, {"adrail|dxbrail": [70, 39]}),
 train("ER-FUJ", ["adrail", "dhaidrail", "fujrail"], 2, {"adrail|dhaidrail": [92, 59], "dhaidrail|fujrail": [25, 19], "adrail|fujrail": [119, 55]}),
 train("ER-LIW", ["adrail", "mzayedrail", "liwarail"], 4, {"adrail|mzayedrail": [53, 49], "mzayedrail|liwarail": [27, 19], "adrail|liwarail": [80, 59]},
       " Liwa trains are only confirmed until 3 January 2027."),
 city("8", 30, ghubaiba=0, ibnbattuta=76),
 city("9", 20, ghubaiba=0, businessbay=36),
 city("21B", 30, ghubaiba=0, sharafdg=9, burjuman=16, adcb=24, max=30, wtc=36, towers=40),
 city("22", 30, dcc=0, stadium=13),
 city("27", 30, union=0, dcc=12, dubaimall=45),
 city("28", 25, oudmethabus=0, adcb=30, dubaimall=72),
 city("29", 30, ghubaiba=0, sharafdg=7, burjuman=12, adcb=17, towers=33, dubaimall=49),
 city("32C", 18, jafiliyabus=0, emirates=13),
 city("33", 30, karamabus=0, dcc=32, emirates=50),
 city("81", 40, moe=0, insurancemarket=4, dubaimall=65),
 city("83", 35, fardan=0, max=41, sharafdg=67, ghubaiba=72),
 city("88", 35, dcc=0, adcb=15, max=20, garmin=70),
 city("91", 30, ghubaiba=0, sharafdg=10, businessbay=41),
 city("93", 30, moe=0, satwabus=68, ghubaiba=97),
 city("C01", 20, t3=0, union=24, sharafdg=65, satwabus=90),
 city("C03", 22, abuhail=0, sharafdg=68, burjuman=77, karamabus=91),
 city("C09", 30, satwabus=0, ghubaiba=36, alras=54, union=67, rigga=72, abuhail=90, qiyadah=102),
 city("C18", 30, oudmethabus=0, oudmetha=14, burjuman=21, sharafdg=27, stadium=80),
 city("X02", 30, union=0, sharafdg=19, satwabus=31),
 city("X23", 38, ghubaiba=0, sharafdg=8, burjuman=17, oudmetha=21),
 city("X92", 25, ghubaiba=0, max=17),
 line("F13", "F13", "bus", ["burjkhalifa", "dubaimall"], 12, 0, None, 8),
]
METRO = {s for l in LINES if l["mode"] == "metro" for s in l["stops"]}
out = {
 "notice": "Curated sample network. Fares and running times are estimates. Check the RTA S'hail app before travelling.",
 "fares": {"zones": {"1": 3, "2": 5, "3": 7.5}, "transfer_window_min": 30},
 "stops": {k: dict(name=n, lat=a, lon=o, zone=z, aliases=al, area=AREA_OF.get(k, "Dubai"),
                       kind="train" if k in RAIL else "metro" if k in METRO else "bus", **({"approx": True} if k in APPROX else {})) for k, (n, a, o, z, al) in STOPS.items()},
 "lines": LINES,
 # Etihad Rail stations that are announced but not open. Known by name, so nobody is sent to one.
 "planned": {"checked": "December 2026", "stations": [
  {"name": "Sharjah University City", "due": "30 March 2027", "match": "university city"},
  {"name": "Mirfa", "due": "early January 2027", "match": "mirfa"},
  {"name": "Al Dhannah", "due": "early January 2027", "match": "dhannah|ruwais"},
  {"name": "Al Sila", "due": "early January 2027", "match": "al sila"}]},
}
if __name__ == "__main__":
    p = Path(__file__).resolve().parent.parent / "data" / "network.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
