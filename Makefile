.PHONY: verify build routing extract
verify:
	python3 -m unittest discover -s tests -v
	node --test tests/guide.test.mjs tests/admin.test.mjs tests/regions.test.mjs tests/webmcp.mjs
build:
ifdef GITHUB_ACTIONS
	npm install --prefix build/minifier --no-save --no-package-lock --ignore-scripts --no-fund --no-audit esbuild@0.28.2
	HEARTACCESS_ESBUILD="$(CURDIR)/build/minifier/node_modules/.bin/esbuild" python3 -m datasets.lookups.build
else
	python3 -m datasets.lookups.build
endif
	node tests/publication.mjs build/site
routing:
	mkdir -p build/bin
	$(CXX) -std=c++17 -O3 -fopenmp -Iservices/routing services/routing/route.cpp -o build/bin/route
	$(CXX) -std=c++17 -O3 -fopenmp -Iservices/routing services/routing/assign.cpp -o build/bin/assign
extract:
	mkdir -p build/bin
	$(CXX) $(CPPFLAGS) -std=c++17 -O3 -fopenmp -Iservices/routing datasets/roads/extract.cpp -lpthread -lz -lzstd -o build/bin/extract

