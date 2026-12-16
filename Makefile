.PHONY: run test build

run:
	python3 -B -u -m bot

test:
	python3 -B -m unittest discover -s tests -v

build:
	docker build --tag pizza-bot-dz12 .
