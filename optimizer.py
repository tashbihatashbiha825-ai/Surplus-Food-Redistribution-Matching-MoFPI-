"""OR-Tools matching, constraint diagnostics, and pickup route optimization."""

import math
from ortools.constraint_solver import pywrapcp, routing_enums_pb2
from ortools.linear_solver import pywraplp


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two GPS points."""
    earth_radius_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * earth_radius_km * math.asin(math.sqrt(a))


def match_donors_to_ngos(
    donors: list, ngos: list, avg_speed_kmph: float = 25.0
) -> tuple[list, list]:
    """
    Match donors to NGOs respecting shelf-life, quantity, distance, and time windows.
    Returns (matches, unmatched_diagnostics).
    """
    if not donors or not ngos:
        return [], []

    solver = pywraplp.Solver.CreateSolver("SCIP")
    if not solver:
        return [], []

    x = {}
    distances = {}
    rejection_reasons = {}

    for i, d in enumerate(donors):
        rejection_reasons[i] = []
        for j, n in enumerate(ngos):
            dist = haversine_km(d["lat"], d["lon"], n["lat"], n["lon"])
            travel_hrs = dist / max(avg_speed_kmph, 1.0)
            distances[(i, j)] = round(dist, 2)

            shelf_ok = travel_hrs <= d["shelf_life_hrs"]
            window_ok = d["available_till_hr"] <= n["open_till_hr"]

            if not shelf_ok:
                rejection_reasons[i].append(
                    f"{n['name']}: travel {travel_hrs:.2f}h > shelf-life {d['shelf_life_hrs']}h"
                )
            elif not window_ok:
                rejection_reasons[i].append(
                    f"{n['name']}: pickup window ({d['available_till_hr']}:00) > NGO close ({n['open_till_hr']}:00)"
                )

            max_kg = min(d["qty_kg"], n["capacity_kg"]) if (shelf_ok and window_ok) else 0
            x[(i, j)] = solver.NumVar(0, max_kg, f"x_{i}_{j}")

    for i, d in enumerate(donors):
        solver.Add(sum(x[(i, j)] for j in range(len(ngos))) <= d["qty_kg"])

    for j, n in enumerate(ngos):
        solver.Add(sum(x[(i, j)] for i in range(len(donors))) <= n["capacity_kg"])

    objective = solver.Objective()
    for (i, j), var in x.items():
        score = 100.0 - distances[(i, j)]
        objective.SetCoefficient(var, score)
    objective.SetMaximization()

    status = solver.Solve()
    matches = []
    allocated_by_donor = {i: 0.0 for i in range(len(donors))}

    if status == pywraplp.Solver.OPTIMAL:
        for (i, j), var in x.items():
            allocated = round(var.solution_value(), 1)
            if allocated > 0.5:
                allocated_by_donor[i] += allocated
                matches.append(
                    {
                        "donor": donors[i],
                        "ngo": ngos[j],
                        "allocated_kg": allocated,
                        "distance_km": distances[(i, j)],
                        "eta_mins": round((distances[(i, j)] / max(avg_speed_kmph, 1.0)) * 60),
                    }
                )

    unmatched = []
    for i, d in enumerate(donors):
        remaining = round(d["qty_kg"] - allocated_by_donor[i], 1)
        if remaining > 0.5:
            if len(rejection_reasons[i]) == len(ngos):
                reason = "All NGOs blocked by constraints (" + "; ".join(rejection_reasons[i][:2]) + ")"
            else:
                reason = "Eligible NGO capacity full or partially saturated"
            unmatched.append(
                {
                    "donor_name": d["name"],
                    "food": d["food"],
                    "unmatched_kg": remaining,
                    "shelf_life_hrs": d["shelf_life_hrs"],
                    "reason": reason,
                }
            )

    return matches, unmatched


def optimize_pickup_route(stops: list) -> tuple[list, float]:
    """Order pickup and drop stops using OR-Tools RoutingModel."""
    if len(stops) <= 1:
        return stops, 0.0
    if len(stops) == 2:
        total_km = round(
            haversine_km(stops[0]["lat"], stops[0]["lon"], stops[1]["lat"], stops[1]["lon"]), 2
        )
        return stops, total_km

    matrix = []
    for a in stops:
        row = [int(haversine_km(a["lat"], a["lon"], b["lat"], b["lon"]) * 1000) for b in stops]
        matrix.append(row)

    manager = pywrapcp.RoutingIndexManager(len(matrix), 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    def dist_callback(from_idx, to_idx):
        return matrix[manager.IndexToNode(from_idx)][manager.IndexToNode(to_idx)]

    transit_idx = routing.RegisterTransitCallback(dist_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_idx)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC

    solution = routing.SolveWithParameters(params)
    if not solution:
        return stops, 0.0

    ordered_stops = []
    total_meters = 0
    idx = routing.Start(0)
    while not routing.IsEnd(idx):
        node = manager.IndexToNode(idx)
        ordered_stops.append(stops[node])
        next_idx = solution.Value(routing.NextVar(idx))
        if not routing.IsEnd(next_idx):
            total_meters += routing.GetArcCostForVehicle(idx, next_idx, 0)
        idx = next_idx

    return ordered_stops, round(total_meters / 1000.0, 2)
