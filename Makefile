ENTORNO ?= env_house_pricing_webapp
PUERTO ?= 8501
EJECUTAR = conda run -n $(ENTORNO) --no-capture-output

.PHONY: ayuda instalar servir probar lint format verificar

ayuda:
	@echo "Objetivos disponibles:"
	@echo "  make instalar   Instala requirements.txt en el entorno $(ENTORNO)"
	@echo "  make servir     Levanta la webapp en http://localhost:$(PUERTO)"
	@echo "  make probar     Corre la suite de pruebas"
	@echo "  make lint       Verifica formato y estilo sin modificar archivos"
	@echo "  make format     Aplica formato y correcciones automaticas"
	@echo "  make verificar  lint + probar, lo que debe pasar antes de un commit"
	@echo ""
	@echo "Variables: ENTORNO=$(ENTORNO)  PUERTO=$(PUERTO)"

instalar:
	$(EJECUTAR) pip install -r requirements.txt

servir:
	$(EJECUTAR) streamlit run app.py --server.port $(PUERTO)

probar:
	$(EJECUTAR) pytest

lint:
	$(EJECUTAR) ruff format --check .
	$(EJECUTAR) ruff check .

format:
	$(EJECUTAR) ruff format .
	$(EJECUTAR) ruff check --fix .

verificar: lint probar
