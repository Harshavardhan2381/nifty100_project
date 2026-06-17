load:
	python src/etl/loader.py

test:
	pytest tests/

report:
	python reports/report.py

dashboard:
	streamlit run dashboard/app.py

api:
	python api/app.py

clean:
	rm -rf __pycache__
	rm -rf .pytest_cache

ratios:
	python src/features/ratio_generator.py

