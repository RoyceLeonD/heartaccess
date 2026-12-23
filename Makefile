.PHONY: verify build routing extract
verify:
	python3 -m unittest discover -s tests -v
	node --test tests/guide.test.mjs
build:
	python3 -m datasets.lookups.build
routing:
	mkdir -p build/bin
	$(CXX) -std=c++17 -O3 -fopenmp -Iservices/routing services/routing/route.cpp -o build/bin/route
	$(CXX) -std=c++17 -O3 -fopenmp -Iservices/routing services/routing/assign.cpp -o build/bin/assign
extract:
	mkdir -p build/bin
	$(CXX) $(CPPFLAGS) -std=c++17 -O3 -fopenmp -Iservices/routing datasets/roads/extract.cpp -lpthread -lz -lzstd -o build/bin/extract
