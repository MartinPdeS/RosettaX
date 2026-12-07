
import dash
from ..state import ScatteringPageState
from .rosetta_validation import RosettaValidation
from RosettaX.workflow.calibration_cards import build_collapsible_section_layout


def build_page_layout(page, sections) -> dash.html.Div:
    """
    Build the scattering page layout from the section instances.
    """
    return dash.html.Div(
        [
            dash.dcc.Store(
                id=page.ids.State.page_state_store,
                data=ScatteringPageState.empty().to_dict(),
                storage_type="session",
            ),
            # Compute coupling shares a callback with validation. Keep its
            # dependencies mounted while the validation card is disabled.
            dash.html.Div(
                RosettaValidation(page=page, section_number=0, card_color="gray").get_layout(),
                hidden=True,
            ),
            dash.html.Div(
                [
                    build_collapsible_section_layout(section, page_name=page.ids.page_name)
                    for section in sections
                ],
                style={
                    "display": "flex",
                    "flexDirection": "column",
                    "gap": "18px",
                },
            ),
        ]
    )
