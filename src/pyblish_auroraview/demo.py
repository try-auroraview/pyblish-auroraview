"""Real file-publishing plugins. Nothing is registered on import."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

import pyblish.api

from .background import BackgroundInstancePlugin


def plugins(root=None, count=8, delay=0.02):
    """Return independent plugin classes operating only in a dedicated directory."""
    root = Path(root) if root else Path(tempfile.mkdtemp(prefix="pyblish-auroraview-"))
    root.mkdir(parents=True, exist_ok=True)

    class CollectFiles(pyblish.api.ContextPlugin):
        """Collect real source assets in an isolated publishing workspace."""

        order = pyblish.api.CollectorOrder
        label = "Collect source assets"

        def process(self, context):
            context.data["workspace"] = str(root)
            for number in range(count):
                path = root / ("asset_{:02d}.txt".format(number + 1))
                if not path.exists():
                    path.write_text(
                        ("mesh vertex data {}\n".format(number) * 5000), encoding="utf-8"
                    )
                instance = context.create_instance(path.stem)
                instance.data.update(
                    family="file",
                    source=str(path),
                    publish=True,
                    label="Asset {:02d}".format(number + 1),
                    reviewed=number != 2,
                )
            self.log.info("Collected %s assets", count)

    class MarkReviewed(pyblish.api.Action):
        label = "Mark assets reviewed"
        on = "failed"
        auroraview_auto_repair = True

        def process(self, context, plugin):
            for instance in context:
                instance.data["reviewed"] = True
            self.log.info("Updated review metadata; validation will run again")

    class ValidateReview(pyblish.api.InstancePlugin):
        """Every asset needs review approval before extraction.

        The supplied Action updates only the demo review metadata.
        """

        order = pyblish.api.ValidatorOrder
        label = "Check review approval"
        families = ["file"]
        actions = [MarkReviewed]

        def process(self, instance):
            if not instance.data.get("reviewed"):
                raise ValueError(
                    "Asset has not been reviewed. Mark it reviewed and validate again."
                )

    class HashFiles(BackgroundInstancePlugin):
        """Read and fingerprint source files concurrently, then commit on the host."""

        order = pyblish.api.ExtractorOrder
        label = "Fingerprint source files"
        families = ["file"]

        def prepare(self, instance):
            return {"path": instance.data["source"], "delay": delay}

        @staticmethod
        def compute(payload, task):
            digest = hashlib.sha256()
            size = os.path.getsize(payload["path"])
            read = 0
            with open(payload["path"], "rb") as stream:
                while True:
                    task.check_cancelled()
                    chunk = stream.read(4096)
                    if not chunk:
                        break
                    digest.update(chunk)
                    read += len(chunk)
                    task.progress(read / max(size, 1), "Fingerprinting source")
                    task.sleep(payload["delay"])
            task.log("Fingerprint complete")
            return {"sha256": digest.hexdigest(), "bytes": read}

        def apply(self, instance, value):
            instance.data["fingerprint"] = value

    class WriteManifest(pyblish.api.ContextPlugin):
        """Atomically write a publish manifest after all worker results commit."""

        order = pyblish.api.IntegratorOrder
        label = "Write publish manifest"

        def process(self, context):
            manifest = {
                "metadata": context.data.get("publish_metadata", {}),
                "assets": [
                    {"name": instance.name, **instance.data["fingerprint"]}
                    for instance in context
                    if instance.data.get("publish", True)
                ],
            }
            target = root / "publish.json"
            temporary = root / "publish.json.tmp"
            temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            os.replace(str(temporary), str(target))
            self.log.info("Wrote manifest for %s assets", len(manifest["assets"]))

    return [CollectFiles, ValidateReview, HashFiles, WriteManifest]
