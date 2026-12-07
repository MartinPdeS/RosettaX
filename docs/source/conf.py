"""RosettaX documentation configuration."""

from pathlib import Path
import sys

from martinpdes_docs import configure

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

project = "RosettaX"
package = "RosettaX"
repository = "MartinPdeS/RosettaX"
globals().update(
    configure(
        project=project,
        package=package,
        version="auto",
        repository=repository,
        logo="_static/logo.svg",
        favicon="_static/favicon.svg",
        gallery_options={"abort_on_example_error": True},
        logo_text="",
        logo_alt_text="RosettaX home",
        html_theme_options={"logo": {"image_dark": "_static/logo-dark.svg"}},
        html_css_files=["layout.css"],
    )
)

# Refresh figures and table data from the same reports published in the repository.
sys.path.insert(0, str(ROOT / "docs"))
extensions = [*extensions, "validation_figures"]
