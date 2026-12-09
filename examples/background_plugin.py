"""Register this plugin alongside existing Pyblish plugins."""

import hashlib

import pyblish.api

from pyblish_auroraview.background import BackgroundInstancePlugin


class Fingerprint(BackgroundInstancePlugin):
    order = pyblish.api.ExtractorOrder
    families = ["file"]

    def prepare(self, instance):
        # Read Qt, Maya and Pyblish data here, on the owner.
        return {"source": instance.data["source"]}

    @staticmethod
    def compute(payload, task):
        digest = hashlib.sha256()
        with open(payload["source"], "rb") as stream:
            while True:
                task.check_cancelled()
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
        task.log("Fingerprint complete")
        return {"sha256": digest.hexdigest()}

    def apply(self, instance, value):
        # Result mutation, Qt signals and DCC API writes belong here.
        instance.data["fingerprint"] = value["sha256"]
