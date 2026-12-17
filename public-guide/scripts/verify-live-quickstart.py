"""Compare the deployed install guide and agent guide to the reviewed commands."""
from html.parser import HTMLParser
import json
import os
import re
import sys
import subprocess
import time
from urllib.error import URLError
from urllib.request import urlopen


class Blocks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self.block = None

    def handle_starttag(self, tag, attrs):
        if tag == "pre":
            self.block = []

    def handle_data(self, data):
        if self.block is not None:
            self.block.append(data)

    def handle_endtag(self, tag):
        if tag == "pre" and self.block is not None:
            self.blocks.append("".join(self.block).strip())
            self.block = None


def fetch(path):
    with urlopen(f"https://lastdb.com/{path}", timeout=30) as response:
        return response.read().decode()


commands = json.loads(sys.argv[1])


def example_commands():
    version = os.environ.get("VERSION", "")
    if not re.fullmatch(r"0\.(23|24)\.[0-9]+", version):
        raise SystemExit("An exact reviewed release version is required to verify the public guide")
    prefix = "LEGACY_" if version.startswith("0.23.") else ""
    source = """import * as api from './src/content/apiExamples.js';
const names = ["SCHEMA_DECLARE", "WRITE_CREATE", "READ_ONE", "CLI_READ_ONE"];
const examples = names.map(name => api[process.argv[1] + name]);
if (examples.some(value => typeof value !== 'string' || !value)) process.exit(1);
console.log(JSON.stringify(examples));"""
    return json.loads(subprocess.check_output(["node", "--input-type=module", "-e", source, prefix], text=True))


examples = example_commands()
# The deployment worker may still be publishing the main build.
deadline = time.monotonic() + (480 if os.environ.get("WAIT_FOR_PUBLICATION") == "true" else 0)
while True:
    try:
        page = Blocks()
        page.feed(fetch("docs/install"))
        guide = fetch("llms.txt")
        missing = [name for name, command in commands.items() if command not in page.blocks or command not in guide]
        developer = Blocks()
        developer.feed(fetch("developer"))
        for index, example in enumerate(examples):
            if (example not in developer.blocks or example not in guide
                    or (index != 2 and example not in page.blocks)):
                missing.append(f"developer example {index + 1}")
        if not missing:
            break
        detail = "The deployed install guide or agent guide differs at " + ", ".join(missing)
    except (URLError, TimeoutError) as error:
        detail = f"Unable to read the deployed quickstart: {error}"
    if time.monotonic() >= deadline:
        raise SystemExit(detail)
    time.sleep(20)
