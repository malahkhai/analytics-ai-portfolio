
import shutil
import tempfile
import unittest
from pathlib import Path

from src.streamlit_budget_adapter import ROOT, load_inputs


class PackagedArtifactTests(unittest.TestCase):

    def test_loads_without_local_outputs_folder(self):
        """The application must load using only its packaged model."""

        with tempfile.TemporaryDirectory() as temp_dir:
            deployment_root = Path(temp_dir)

            # Create the directories available in our deployment.
            data_dir = deployment_root / "data"
            artifact_dir = deployment_root / "artifacts"

            data_dir.mkdir()
            artifact_dir.mkdir()

            # Copy the four synthetic datasets.
            for filename in (
                "campaigns.csv",
                "campaign_daily.csv",
                "crm_leads.csv",
                "crm_opportunities.csv",
            ):
                shutil.copy2(
                    ROOT / "data" / filename,
                    data_dir / filename,
                )

            # Copy the validated calibration artifact.
            shutil.copy2(
                ROOT / "artifacts" / "response_calibration.json",
                artifact_dir / "response_calibration.json",
            )

            # Simulate a deployment without local development outputs.
            self.assertFalse(
                (deployment_root / "outputs").exists()
            )

            # Load through the application's real data loader.
            data = load_inputs(root=deployment_root)

            self.assertEqual(len(data["campaigns"]), 30)
            self.assertEqual(len(data["daily"]), 5400)
            self.assertTrue(data["calibration"])


if __name__ == "__main__":
    unittest.main()
