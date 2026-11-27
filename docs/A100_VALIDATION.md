# A100 runner validation

The repository's self-hosted GitHub Actions runner is labelled `marico`.

## Observed hardware

The first successful runner allocation reported:

- GPU: NVIDIA A100-SXM4-40GB
- VRAM: 40,960 MiB
- Driver: 550.90.07
- Runner name: `marico`

This hardware visibility check was executed inside GitHub Actions and passed. It confirms that the runner can see the expected A100 device.

## Workload policy

The prototype's order validation, product ranking, stock checking, and confirmation gates are deterministic application logic. They do not require model training or GPU inference. The A100 workflow therefore validates hardware visibility and runs the same application acceptance suite; it does not claim a trained model or GPU performance benchmark.

For an optional LLM realisation layer, operators can configure a compatible private inference endpoint. It must not be allowed to override distributor inventory, billing price, order validation, or retailer confirmation state.

The permanent workflow supports an A100 run from a deliberate commit whose message contains `A100`, or by manual workflow dispatch.
