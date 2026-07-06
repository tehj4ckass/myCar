from test_trips import detect_trips
from test_trips_optimized import detect_trips_optimized

trips_orig = detect_trips()
trips_opt = detect_trips_optimized()

assert len(trips_orig) == len(trips_opt), f"{len(trips_orig)} != {len(trips_opt)}"

for i in range(len(trips_orig)):
    t_orig = trips_orig[i]
    t_opt = trips_opt[i]
    for key in t_orig:
        if t_orig[key] != t_opt[key]:
            print(f"Mismatch in trip {i} key {key}: orig={t_orig[key]}, opt={t_opt[key]}")

print("Verification complete.")
