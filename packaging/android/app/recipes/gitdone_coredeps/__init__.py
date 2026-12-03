"""Candidate local p4a recipe. Full CI integration is not yet verified."""
from pathlib import Path
import os
import subprocess
import sys
from pythonforandroid.recipe import Recipe


class GitDoneCoreDepsRecipe(Recipe):
    version = "1"
    url = None
    depends = ["python3"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def should_build(self, arch):
        return True

    def build_arch(self, arch):
        assert arch.arch == "arm64-v8a" and self.ctx.ndk_api == 28
        assert self.ctx.python_recipe.version == "3.14.10"
        # p4a normally drops .py after byte-compilation. Retain the verified wheel
        # sources for resource/introspection support and exact payload provenance.
        self.ctx.python_recipe.site_packages_filen_blacklist = [
            value for value in self.ctx.python_recipe.site_packages_filen_blacklist if value != "*.py"
        ]
        # These official wheels contain resource/test files too. Preserve their
        # complete audited members rather than dropping a directory called tests.
        self.ctx.python_recipe.site_packages_dir_blacklist = {
            value for value in self.ctx.python_recipe.site_packages_dir_blacklist if value != "tests"
        }
        root = Path(self.ctx.python_recipe.get_python_root(arch))
        host = Path(self.ctx.hostpython)
        work = Path(self.get_build_dir(arch.arch))
        work.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            sys.executable, str(Path(__file__).with_name("build_coredeps.py")),
            "--work", str(work),
            "--destination", self.ctx.get_python_install_dir(arch.arch),
            "--target-python-root", str(root),
            "--host-python", str(host),
            "--ndk", self.ctx.ndk_dir,
            "--maturin", os.environ["GITDONE_MATURIN"],
        ], check=True)


recipe = GitDoneCoreDepsRecipe()
