.PHONY: setup lint test validate metrics-preview metrics-validate readme-update readme-validate

setup:
	python -m pip install -r requirements-dev.txt
	pre-commit install --install-hooks --hook-type pre-commit
	pre-commit install --install-hooks --hook-type commit-msg
	pre-commit install --install-hooks --hook-type pre-push

lint:
	pre-commit run --all-files

test:
	pytest -q

validate:
	pre-commit run --all-files && pytest -q

metrics-preview:
	@echo "Expected generated files:"
	@printf '%s\n' metrics/base.svg metrics/calendar.svg metrics/languages.svg metrics/repos.svg metrics/activity.svg metrics/skyline.svg
	@echo "Warning: metrics SVGs are generated in CI by .github/workflows/metrics.yml."

metrics-validate:
	@failed=0; \
	for file in metrics/base.svg metrics/calendar.svg metrics/languages.svg metrics/repos.svg metrics/activity.svg metrics/skyline.svg; do \
		if [ ! -f "$$file" ]; then \
			echo "Missing metrics file: $$file" >&2; \
			failed=1; \
		elif grep -qF 'Something went wrong' "$$file"; then \
			echo "Metrics error placeholder found in: $$file" >&2; \
			failed=1; \
		fi; \
	done; \
	exit "$$failed"

readme-update:
	python scripts/update_readme.py

readme-validate:
	python scripts/update_readme.py --self-test
