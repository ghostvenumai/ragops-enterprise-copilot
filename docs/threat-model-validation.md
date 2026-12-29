# Threat Model Validation

`make verify` writes its reports to the ignored folder `runtime/evidence/`;
`make evidence` publishes a passed run to `evidence/`. The validation
links tests to controls and records missing optional tools without inventing
results.
