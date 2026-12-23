"""Task taxonomy. Codes are public to the fleet, scene identities are private."""
CLASSES = [
    ('classic_sedan', 'Classic sedan', 'Separate short trunk behind the rear window', '000-1'),
    ('compact_hatch', 'Compact hatch', 'Short rear with glass extending to the tailgate', '005-2'),
    ('touring_wagon', 'Touring wagon', 'Low body with an extended roof over the luggage compartment', '020-1'),
    ('convertible_roadster', 'Convertible roadster', 'Open cabin with visible seats', '017-1'),
    ('compact_suv', 'Compact SUV', 'High clearance, short front overhang and broad wheel arches', '022-1'),
    ('family_minivan', 'Family minivan', 'Long cabin, continuous side windows and short hood', '026-2'),
    ('pickup', 'Pickup', 'Separate open bed behind the cab', '034-1'),
    ('van', 'Van', 'Integrated cab and enclosed cargo compartment', '036-1'),
    ('city_bus', 'City bus', 'Long rectangular body with multiple low-floor doors', '040-2'),
    ('double_deck_bus', 'Double deck bus', 'Tall body with two rows of windows on separate decks', '044-2'),
    ('coach', 'Coach', 'High windows with luggage bays underneath', '045-2'),
    ('school_bus', 'School bus', 'Long hood with dense rows of small side windows', '049-2'),
    ('box_truck', 'Box truck', 'Separate cab and rectangular enclosed box', '050-2'),
    ('refrigerated_truck', 'Refrigerated truck', 'Cooling unit above the front of the box', '053-2'),
    ('flatbed', 'Flatbed', 'Low open platform without high side walls', '055-2'),
    ('dump_truck', 'Dump truck', 'Wide open tipping bed with deep sides', '056-2'),
    ('tanker', 'Tanker', 'Lengthwise cylindrical tank with top hatches', '057-2'),
    ('refuse_truck', 'Refuse truck', 'Compactor body and lift mechanism', '059-2'),
    ('utility_bucket_truck', 'Utility bucket truck', 'Long articulated boom with a work basket', '062-2'),
    ('cement_mixer', 'Cement mixer', 'Angled spindle-shaped mixing drum', '065-2'),
    ('fire_engine', 'Fire engine', 'Equipment bays, hose and roof ladder', '066-2'),
    ('minibus', 'Minibus', 'Short body with several rows of passenger windows', '047-2'),
    ('ambulance', 'Ambulance', 'Medical compartment, emergency lights and markings', '068-2'),
    ('tractor_trailer', 'Tractor trailer', 'Tractor coupled to an extra-long separate trailer', '063-2'),
    ('luxury_sedan', 'Luxury sedan', 'Long wheelbase, large trunk and long hood', '003-1'),
    ('electric_hatchback', 'Electric hatchback', 'Short hood with an aerodynamic hatchback roof', '008-1'),
    ('retro_city_car', 'Retro city car', 'Narrow, short body with a square roof', '010-1'),
    ('sport_fastback', 'Sport fastback', 'Low roof tapering continuously towards the rear', '012-1'),
    ('sports_coupe', 'Sports coupe', 'Two doors, short cabin and long hood', '014-1'),
    ('electric_suv', 'Electric SUV', 'Tall body with streamlined front and roof bars', '024-1'),
    ('taxi_sedan', 'Taxi sedan', 'Sedan or high-roof car with taxi roof light', '029-1'),
    ('electric_taxi', 'Electric taxi', 'Wide streamlined body with taxi roof light', '031-1'),
    ('taxi_van', 'Taxi van', 'Van cabin with taxi markings', '032-1'),
    ('street_sweeper', 'Street sweeper', 'Short tall body with circular front brushes', '070-1'),
    ('tow_truck', 'Tow truck', 'Low rear loading ramp and towing mechanism', '071-1'),
    ('food_truck', 'Food truck', 'Side service window in the enclosed body', '072-1'),
    ('postal_van', 'Postal van', 'Short box with postal markings', '073-1'),
    ('snowplow', 'Snowplow', 'Extra-wide front snow blade', '074-1'),
]
PUBLIC=[dict(code=i,label=l,name=n,feature=f,reference=k) for i,(l,n,f,k) in enumerate(CLASSES,1)]
CODE={x['code']:x['label'] for x in PUBLIC}
CUE=' '.join(f"{r['code']} {r['name']}({r['feature']})" for r in PUBLIC)


# Deployment assets and public studio exemplars have disjoint GLB keys.
FLEET = {
    "classic_sedan": ("000-0", "001-0", "002-0"),
    "compact_hatch": ("005-0", "006-1"),
    "touring_wagon": ("020-0", "021-0"),
    "convertible_roadster": ("017-0", "018-0"),
    "compact_suv": ("022-2", "023-0"),
    "family_minivan": ("026-0", "028-0"),
    "pickup": ("034-0", "035-0"),
    "van": ("036-0", "036-2"),
    "city_bus": ("040-0", "040-1"),
    "double_deck_bus": ("044-0", "044-1"),
    "coach": ("045-0", "045-1"),
    "school_bus": ("049-0", "049-1"),
    "box_truck": ("050-0",),  # 052-0 is visibly an open drop-side bed, not an enclosed body.
    "refrigerated_truck": ("053-0", "054-0"),
    "flatbed": ("055-0", "055-1"),
    "dump_truck": ("056-0", "056-1"),
    "tanker": ("057-0", "057-1"),
    "refuse_truck": ("059-0",),
    "utility_bucket_truck": ("062-0", "062-1"),
    "cement_mixer": ("065-0", "065-1"),
    "fire_engine": ("066-0", "066-1"),
    "minibus": ("047-0", "048-0"),
    "ambulance": ("068-0", "069-0"),
    "tractor_trailer": ("063-0",),
    "luxury_sedan": ("003-0","004-0"),
    "electric_hatchback": ("008-0","009-0"),
    "retro_city_car": ("010-0","011-0"),
    "sport_fastback": ("012-0","013-0"),
    "sports_coupe": ("014-0","015-0","016-0"),
    "electric_suv": ("024-0","024-2"), # 025 is over 3.3 m wide.
    "taxi_sedan": ("029-0","030-0"),
    "electric_taxi": ("031-0",),
    "taxi_van": ("032-0","032-2"),
    "street_sweeper": ("070-0","070-2"),
    "tow_truck": ("071-0",),
    "food_truck": ("072-0",),
    "postal_van": ("073-0",),
    "snowplow": ("074-0","074-2"),
}

# Uniform factors applied to the entire GLB including its clearance envelope.
# The 040 buses span 3.20+ m before scaling. The 044 double decker is over
# 5.6 m tall. The bucket truck's deployed stabilisers and the raised dump
# bed intentionally retain their extra width / height for the full check.
SCALE = dict(city_bus=.84, double_deck_bus=.80, coach=.89, school_bus=.94,
             refuse_truck=.89, tractor_trailer=.84, dump_truck=.9)


SCALE.update({"tow_truck":.91,"food_truck":.94,"postal_van":.93,"snowplow":.92})
assert list(FLEET) == list(CODE.values()) and len(PUBLIC)==38
assert not {r['reference'] for r in PUBLIC}.intersection(k for group in FLEET.values() for k in group)
# Alternate public body examples for a class with several distinct base shapes.
# As in the visual gallery, all .glb keys are held out of the deployment inventory.
ADDITIONAL = {
    1: ('001-1','002-1'),2: ('006-2',),3: ('021-1',),4:('018-1',),
    5: ('023-1',),6: ('028-1',),7:('035-1',),14:('054-1',),
    22: ('048-1',),23: ('069-1',),25: ('004-1',),26: ('009-1',),
    27: ('011-1',),28: ('013-1',),29: ('015-1','016-1'),31: ('030-1',),
}
# Additional widths/lengths for visually adjacent passenger-car body styles.
EXTRA = {2:('005-1','006-0'),3:('020-2','021-2'),31:('029-2',)}
STUDIO_BASE = [dict(row,reference=key) for row in PUBLIC
          for key in (row['reference'],*ADDITIONAL.get(row['code'],()))]
STUDIO_EXTRA = [dict(row,reference=key) for row in PUBLIC for key in EXTRA.get(row['code'],())]
STUDIO = STUDIO_BASE+STUDIO_EXTRA
assert not {r['reference'] for r in STUDIO}.intersection(k for group in FLEET.values() for k in group)
