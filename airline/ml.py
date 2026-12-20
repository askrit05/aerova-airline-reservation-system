from functools import lru_cache

from sklearn.ensemble import RandomForestRegressor


@lru_cache(maxsize=1)
def get_fare_model():
    features = []
    fares = []
    distances = (543, 1189, 1805, 2963, 3983, 7200)
    booking_windows = (1, 3, 7, 14, 30, 60, 90)
    occupancy_levels = (0.10, 0.30, 0.50, 0.70, 0.90)
    departure_hours = (6, 9, 13, 17, 21)

    for distance in distances:
        for days_before in booking_windows:
            for occupancy in occupancy_levels:
                for hour in departure_hours:
                    for weekend in (0, 1):
                        features.append(
                            [distance, days_before, occupancy, hour, weekend]
                        )
                        advance_factor = (
                            1.28 if days_before <= 2
                            else 1.12 if days_before <= 7
                            else 1.00 if days_before <= 30
                            else 0.88
                        )
                        occupancy_factor = 0.84 + 0.42 * occupancy
                        time_factor = 1.06 if hour in (6, 21) else 1.0
                        weekend_factor = 1.07 if weekend else 1.0
                        fares.append(
                            max(
                                45.0,
                                (48 + distance * 0.105)
                                * advance_factor
                                * occupancy_factor
                                * time_factor
                                * weekend_factor,
                            )
                        )

    model = RandomForestRegressor(
        n_estimators=60,
        max_depth=12,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=1,
    )
    model.fit(features, fares)
    return model


def predict_fare(distance_km, days_before, occupancy, departure_hour, weekend):
    feature = [
        [
            float(distance_km),
            max(int(days_before), 0),
            min(max(float(occupancy), 0.0), 1.0),
            int(departure_hour),
            int(bool(weekend)),
        ]
    ]
    return max(45.0, float(get_fare_model().predict(feature)[0]))
