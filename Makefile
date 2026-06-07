.PHONY: venv install run check

venv:
	python3 -m venv .venv

install: venv
	.venv/bin/python -m pip install -e .

run:
	.venv/bin/discord-bot

check:
	python3 -m compileall src/discord_bot