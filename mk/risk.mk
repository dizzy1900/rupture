# The risk gate (C2: ground motion -> loss -> avoided loss). Registered in
# src/rupture/validation/registry.py like every other gate.
VALIDATE_GATES += validate-risk

.PHONY: validate-risk
validate-risk: ## ground motion -> loss -> avoided loss, offline (GSIM vectors, intervals, contract)
	$(RUN) rupture validate risk
