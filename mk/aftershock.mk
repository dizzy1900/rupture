# The aftershock gate registers itself (see mk/README.md). Unlike the six Prompt-1 gates it also
# has to define its own target: `aftershock` is a new gate name, so the Makefile has no rule for
# it, and the Makefile is not edited by a worktree. The recipe is the same one line every gate
# uses.
VALIDATE_GATES += validate-aftershock

.PHONY: validate-aftershock
validate-aftershock: ## the aftershock service's fits, horizons and refusals
	$(RUN) rupture validate aftershock
