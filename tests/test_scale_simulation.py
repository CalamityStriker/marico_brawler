from scripts.scale_simulation import simulate


def test_capacity_simulation_is_reproducible_and_conservative():
    first = simulate(attempts=25_000, seed=20261128)
    second = simulate(attempts=25_000, seed=20261128)
    assert first == second
    estimates = first["capacity_estimates"]
    assert estimates["required_channels_at_target_utilisation_analytic"] > estimates["peak_concurrency_by_little_law"]
    assert first["assumptions"]["unique_outlet_attempts_per_day"] == 25_000
    assert "capacity model only" in first["scope_note"].lower()
