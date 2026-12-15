"""ZIP -> neighborhood-area labels and map centres (shared by merge and site build)."""
AREAS = {
    '98177': ('Broadview / Blue Ridge', 47.742, -122.372),
    '98133': ('Bitter Lake / Haller Lake', 47.733, -122.343),
    '98125': ('Lake City / Northgate', 47.716, -122.298),
    '98117': ('Crown Hill / N Ballard', 47.689, -122.379),
    '98103': ('Fremont / Green Lake / Greenwood', 47.674, -122.343),
    '98115': ('Wedgwood / Ravenna / View Ridge', 47.684, -122.293),
    '98107': ('Ballard', 47.668, -122.378),
    '98105': ('U District / Laurelhurst', 47.661, -122.290),
    '98199': ('Magnolia', 47.648, -122.398),
    '98119': ('Queen Anne West', 47.637, -122.369),
    '98109': ('Queen Anne / Westlake', 47.630, -122.348),
    '98102': ('Eastlake / N Capitol Hill', 47.636, -122.321),
    '98112': ('Madison Park / Montlake', 47.630, -122.293),
    '98101': ('Downtown', 47.610, -122.335),
    '98122': ('Central District / Madrona', 47.611, -122.302),
    '98144': ('Mt Baker / N Beacon Hill', 47.585, -122.300),
    '98116': ('West Seattle: Admiral / Alki', 47.574, -122.398),
    '98126': ('West Seattle: High Point', 47.548, -122.373),
    '98108': ('Beacon Hill / Georgetown', 47.545, -122.313),
    '98118': ('Columbia City / Rainier Valley', 47.541, -122.272),
    '98106': ('Delridge / Highland Park', 47.533, -122.352),
    '98136': ('Fauntleroy / Arbor Heights', 47.531, -122.392),
    '98146': ('White Center / Shorewood', 47.500, -122.356),
    '98168': ('Boulevard Park / Riverton', 47.492, -122.300),
    '98178': ('Rainier Beach / Skyway', 47.500, -122.250),
}
# ZIPs that include unincorporated King County; flagged on the map filter "Seattle city only".
PARTLY_OUTSIDE_CITY = {'98146', '98168', '98178'}


def area_name(zip_code):
    return AREAS.get(str(zip_code), ('Other', 0, 0))[0]
