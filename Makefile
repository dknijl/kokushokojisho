.PHONY: setup up down db-migrate test test-unit test-db test-ui build verify backup ocr-check ocr-inference
setup:
	python3 scripts/setup.py
up: setup
	./scripts/compose up -d --wait db
	python3 scripts/migrate.py
	./scripts/compose up -d --build web api
down:
	./scripts/compose down
db-migrate:
	python3 scripts/migrate.py
build:
	./scripts/compose build web etl
test-unit:
	./scripts/compose run --rm --no-deps --entrypoint python etl -m unittest discover -s etl/tests -v
test-db:
	python3 scripts/integration.py
test-ui:
	./scripts/compose run --rm --no-deps node run check
test: test-unit test-db test-ui
verify:
	python3 scripts/verify.py
backup:
	python3 scripts/backup.py
ocr-check: .runtime/ocr-check.so
.runtime/ocr-check.so: scripts/ocr_check.lisp
	mkdir -p .runtime
	lispect build --shared --batch '(sum review-line (u32 7 0 1 2 3 4 5 6))' $< -o $@
ocr-inference: .runtime/ocr-inference.so
.runtime/ocr-inference.so: scripts/ocr_inference.lisp
	mkdir -p .runtime
	lispect build --shared $< -o $@

# ARM64 OCR. Keep generated code and local model/layout exports out of Git.
OCR_DIR := .runtime/ocr-native
OCR_MLX := $(abspath $(firstword $(wildcard .runtime/lite-env/lib/python*/site-packages/mlx)))
OCR_LIBS := /opt/homebrew/opt
.PHONY: ocr-native ocr-export
ocr-native: .runtime/kojimaru-ocr
ocr-export:
	.runtime/lite-env/bin/python scripts/export_native_ocr.py
$(OCR_DIR)/bundle.h: scripts/export_native_ocr.py scripts/ndlocr_metal.py scripts/ndlocr_domain.py scripts/ndlocr.py config/extraction/printed-layout.json config/extraction/genkai-metal-v3.json config/extraction/genkai-metal-v3.safetensors config/extraction/genkai-metal-v2-bias.json
	.runtime/lite-env/bin/python scripts/export_native_ocr.py
$(OCR_DIR)/core.o: scripts/ocr_inference.lisp scripts/ocr_check.lisp scripts/lispect_ocr/routes.lisp scripts/native_ocr/recognize.lisp
	mkdir -p $(OCR_DIR)
	cat $^ > $(OCR_DIR)/core.lisp
	lispect emit-c --shared $(OCR_DIR)/core.lisp > $(OCR_DIR)/core.c
	clang -O3 -flto -arch arm64 -c $(OCR_DIR)/core.c -o $@
$(OCR_DIR)/lib/.ready: $(OCR_MLX)/lib/libmlx.dylib $(OCR_MLX)/lib/libjaccl.dylib $(OCR_MLX)/lib/mlx.metallib
	mkdir -p $(OCR_DIR)/lib
	cp $^ $(OCR_DIR)/lib/
	touch $@
.runtime/kojimaru-ocr: $(OCR_DIR)/core.o $(OCR_DIR)/bundle.h $(OCR_DIR)/lib/.ready $(wildcard scripts/native_ocr/*.h) scripts/native_ocr/main.cpp
	clang++ -std=c++20 -arch arm64 -O3 -flto -I$(OCR_DIR) -I$(OCR_MLX)/include \
	  -I$(OCR_LIBS)/jpeg-turbo/include -I$(OCR_LIBS)/json-c/include \
	  scripts/native_ocr/main.cpp $(OCR_DIR)/core.o $(OCR_LIBS)/jpeg-turbo/lib/libturbojpeg.a \
	  $(OCR_LIBS)/json-c/lib/libjson-c.a -L$(OCR_DIR)/lib -Wl,-rpath,@executable_path/ocr-native/lib -lmlx -o $@

# The OCR program is entirely Lispect. Native MLX and JPEG primitives come
# from the optional Lispect compiler target in the adjacent source checkout.
LISPECT_SRC ?= ../lispect
LISPECT_MLX := $(LISPECT_SRC)/tools/lispect-mlx
LISPECT_COMPILER := $(LISPECT_SRC)/target/mlx/lispect
LISPECT_OCR := $(wildcard scripts/lispect_ocr/*.lisp)
.PHONY: ocr-lispect
ocr-lispect: .runtime/lispect-ocr
$(LISPECT_COMPILER): $(LISPECT_SRC)/compiler/lispect.lisp $(LISPECT_SRC)/compiler/lispect.h
	$(MAKE) -C $(LISPECT_SRC) mlx
$(OCR_DIR)/reader.lisp: $(OCR_DIR)/bundle.h scripts/ocr_check.lisp scripts/ocr_inference.lisp $(LISPECT_OCR) $(LISPECT_COMPILER)
	$(LISPECT_COMPILER) verify scripts/ocr_check.lisp
	$(LISPECT_COMPILER) verify scripts/ocr_inference.lisp
	$(LISPECT_COMPILER) verify scripts/lispect_ocr/routes.lisp
	sed -n 's/^constexpr char bundle_sha\[\] = \(".*"\);$$/(defun bundle-hash () str \1)/p' $< > $@.tmp
	# The checker theorem runs separately. Device effects have no proof model.
	sed '/^(defthm /,$$d' scripts/ocr_check.lisp >> $@.tmp
	cat scripts/ocr_inference.lisp $(LISPECT_OCR) >> $@.tmp
	$(LISPECT_MLX) check $@.tmp
	mv $@.tmp $@
.runtime/lispect-ocr: $(OCR_DIR)/reader.lisp $(OCR_DIR)/lib/.ready $(LISPECT_MLX) $(LISPECT_SRC)/compiler/lispect-mlx.h $(LISPECT_SRC)/compiler/jpeg.lisp
	LISPECT_MLX_DIR=$(OCR_MLX) LISPECT_MLX_RPATH=@executable_path/ocr-native/lib $(LISPECT_MLX) build $< -o $@
