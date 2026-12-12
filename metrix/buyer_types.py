"""Who comes for a product. Anchors are named by hand from the links between products."""

import numpy as np

from metrix.history import History
from metrix.methods.votes import fit_votes

ANCHORS = {
    "дети": ("S10", "S24", "S15", "S08", "S06", "S04"),
    "перекус на ходу": ("S19", "S20", "S05", "S22", "S27", "S29", "S26", "S02"),
    "домой для семьи": ("S11", "S12", "S23", "S28", "S32"),
    "премиум": ("S13", "S14", "S18", "S21", "S25"),
    "хозяева животных": ("S34", "S35", "S36", "S37", "S38", "S40"),
}


def buyer_types_of(history: History) -> np.ndarray:
    """Anchors keep their type; every other product joins the type it is linked to most."""
    skus = history.dataset.skus["sku_id"].to_numpy()
    links = fit_votes(history).links
    present = {name: np.isin(skus, anchors) for name, anchors in ANCHORS.items() if np.isin(skus, anchors).any()}
    names = np.array(list(present))
    closeness = np.column_stack([links[:, members].mean(1) for members in present.values()])
    nearest = names[closeness.argmax(1)]
    for name, members in present.items():
        nearest = np.where(members, name, nearest)
    return nearest
