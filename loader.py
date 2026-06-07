import logging
from pathlib import Path
from datetime import datetime

import pandas as pd

from conv_utils.utilities import df_to_csv

logger = logging.getLogger(__name__)


def save_all(
    outputs: list[tuple[pd.DataFrame, str]],
    client_id: str,
    output_dir: str,
) -> list[dict]:

    run_id   = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_dir = str(Path(output_dir) / client_id / run_id)

    saved = []
    for df, filename in outputs:
        if df is None or df.empty:
            logger.warning(f"Pulando '{filename}': DataFrame vazio")
            continue

        df_to_csv(df, filename, export_path=dest_dir)

        saved.append({
            "filename":  filename,
            "client_id": client_id,
            "run_id":    run_id,
            "rows":      len(df),
            "path":      str(Path(dest_dir) / filename),
        })

    logger.info(f"Total salvo: {len(saved)} arquivo(s) — run_id: {run_id}")
    return saved