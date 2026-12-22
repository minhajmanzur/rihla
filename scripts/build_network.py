"""Writes data/network.json. Stop positions are approximate, to within a few hundred metres."""
import json
from pathlib import Path

# id: (name, lat, lon, fare zone, extra names)
STOPS = {
 "jubail": ("Al Jubail Bus Station", 25.3513, 55.3790, 0, ["sharjah", "al jubail", "jubail", "sharjah bus station", "rolla"]),
 "muwaileh": ("Muwaileh Bus Terminal", 25.3050, 55.4550, 0, ["muwaileh", "muwailih"]),
 "abudhabi": ("Abu Dhabi Central Bus Station", 24.4710, 54.3730, 0, ["abu dhabi", "abu dhabi bus station"]),
 "centrepoint": ("Centrepoint", 25.2301, 55.3914, 5, ["rashidiya"]),
 "emirates": ("Emirates", 25.2410, 55.3657, 5, ["emirates station"]),
 "t3": ("Airport Terminal 3", 25.2447, 55.3593, 5, ["terminal 3", "dubai airport", "dxb"]),
 "t1": ("Airport Terminal 1", 25.2484, 55.3525, 5, ["terminal 1"]),
 "ggico": ("GGICO", 25.2497, 55.3400, 5, ["al garhoud"]),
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
 "onpassive": ("Onpassive", 25.1552, 55.2285, 2, ["al safa"]),
 "equiti": ("Equiti", 25.1265, 55.2076, 2, ["umm al sheif"]),
 "moe": ("Mall of the Emirates", 25.1211, 55.2003, 2, ["ski dubai", "emirates mall"]),
 "mashreq": ("Mashreq", 25.1148, 55.1907, 2, ["al barsha", "barsha"]),
 "internetcity": ("Dubai Internet City", 25.1022, 55.1739, 2, ["internet city", "media city"]),
 "sobha": ("Sobha Realty", 25.0800, 55.1476, 2, ["dubai marina", "marina"]),
 "dmcc": ("DMCC", 25.0708, 55.1386, 2, ["jlt", "jumeirah lakes towers"]),
 "jabalali": ("Jabal Ali", 25.0577, 55.1270, 2, ["jebel ali"]),
 "ibnbattuta": ("Ibn Battuta", 25.0447, 55.1172, 1, ["ibn battuta mall"]),
 "expo": ("Expo 2020", 24.9636, 55.1484, 1, ["expo city", "expo"]),
 "etisalat": ("e& (Etisalat)", 25.2548, 55.4010, 5, ["etisalat", "etisalat by e&", "e&"]),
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
 "fahidi": ("Al Fahidi", 25.2582, 55.2977, 6, ["bur dubai", "meena bazaar"]),
 "oudmetha": ("Oud Metha", 25.2437, 55.3160, 6, []),
 "healthcare": ("Dubai Healthcare City", 25.2309, 55.3228, 6, ["healthcare city"]),
 "jadaf": ("Al Jadaf", 25.2254, 55.3339, 6, ["jaddaf"]),
 "creek": ("Creek", 25.2189, 55.3390, 6, ["creek station"]),
}
TRUNK = "centrepoint emirates t3 t1 ggico dcc rigga union burjuman adcb max wtc towers difc burjkhalifa businessbay onpassive equiti moe mashreq internetcity sobha dmcc jabalali".split()
GREEN = "etisalat qusais freezone nahda stadium qiyadah abuhail abubaker salahdin union baniyas goldsouq alras ghubaiba fahidi burjuman oudmetha healthcare jadaf creek".split()

def line(id, name, mode, stops, headway, speed, fare=None, minutes=None, towards=None):
    return dict(id=id, name=name, mode=mode, stops=stops, headway=headway, kmh=speed, flat_fare=fare,
                minutes=minutes, towards=towards or [stops[0], stops[-1]])

LINES = [
 line("RED-E", "Red Line", "metro", TRUNK + ["expo"], 8, 42),
 line("RED-I", "Red Line", "metro", TRUNK + ["ibnbattuta"], 8, 42),
 line("GREEN", "Green Line", "metro", GREEN, 7, 34),
 line("E303", "E303", "bus", ["jubail", "union"], 15, 0, 12, 45),
 line("E306", "E306", "bus", ["jubail", "ghubaiba"], 15, 0, 12, 50),
 line("E307", "E307", "bus", ["jubail", "dcc"], 20, 0, 12, 45),
 line("E307A", "E307A", "bus", ["jubail", "abuhail"], 20, 0, 12, 35),
 line("E308", "E308", "bus", ["jubail", "stadium"], 25, 0, 12, 35),
 line("E315", "E315", "bus", ["muwaileh", "etisalat"], 25, 0, 12, 40),
 line("E101", "E101", "bus", ["ibnbattuta", "abudhabi"], 20, 0, 25, 110),
 line("29", "29", "bus", ["ghubaiba", "dubaimall"], 20, 0, None, 40),
 line("F13", "F13", "bus", ["burjkhalifa", "dubaimall"], 12, 0, None, 8),
]
out = {
 "notice": "Curated demo network. Fares and running times are estimates. Check the RTA S'hail app before travelling.",
 "fares": {"zones": {"1": 3, "2": 5, "3": 7.5}, "transfer_window_min": 30},
 "stops": {k: dict(name=n, lat=a, lon=o, zone=z, aliases=al) for k, (n, a, o, z, al) in STOPS.items()},
 "lines": LINES,
}
if __name__ == "__main__":
    p = Path(__file__).resolve().parent.parent / "data" / "network.json"
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
