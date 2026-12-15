import unittest

from smartcut.update_service import _validate_manifest


class UpdateManifestValidationTests(unittest.TestCase):
    def manifest(self, wheel_url, version="0.2.4"):
        return {
            "version": version,
            "wheel_url": wheel_url,
            "sha256": "a" * 64,
            "release_notes": "test",
        }

    def test_accepts_official_github_release_asset_from_pages_manifest(self):
        url = "https://github.com/pokujopo/pokuai/releases/download/v0.2.4/pokuai_engine-0.2.4-py3-none-any.whl"
        result = _validate_manifest(
            self.manifest(url),
            "https://pokujopo.github.io/pokuai/releases/latest.json",
        )
        self.assertEqual(result["version"], "0.2.4")
        self.assertEqual(result["wheel_url"], url)

    def test_rejects_other_github_repository(self):
        url = "https://github.com/attacker/payload/releases/download/v0.2.4/payload.whl"
        with self.assertRaises(ValueError):
            _validate_manifest(self.manifest(url), "https://pokujopo.github.io/pokuai/releases/latest.json")

    def test_rejects_github_release_tag_version_mismatch(self):
        url = "https://github.com/pokujopo/pokuai/releases/download/v0.2.3/pokuai_engine-0.2.4-py3-none-any.whl"
        with self.assertRaises(ValueError):
            _validate_manifest(self.manifest(url), "https://pokujopo.github.io/pokuai/releases/latest.json")

    def test_rejects_non_https_wheel(self):
        url = "http://github.com/pokujopo/pokuai/releases/download/v0.2.4/pokuai_engine-0.2.4.whl"
        with self.assertRaises(ValueError):
            _validate_manifest(self.manifest(url), "https://pokujopo.github.io/pokuai/releases/latest.json")


if __name__ == "__main__":
    unittest.main()
