"""Met le fichier Excel d'une simulation à jour avec son nom et son statut actuels.

Le notebook Fabric écrit l'Excel une seule fois, au calcul. Le renommage et le changement de statut ne
modifient que la table Simulation : on reporte donc ces deux valeurs au moment du téléchargement,
dans l'onglet « Simulation » (colonnes DESC_SIM et Statut).
"""
import io

from openpyxl import load_workbook


def sync_workbook(content, sim_id, name, status):
    """Retourne le contenu .xlsx avec le nom et le statut actuels du scénario."""
    book = load_workbook(io.BytesIO(content))
    if "Simulation" not in book.sheetnames:
        return content
    sheet = book["Simulation"]
    columns = {str(c.value).lower(): c.column for c in sheet[1] if c.value}
    if "id_sim" not in columns:
        return content

    for row in range(2, sheet.max_row + 1):
        if sheet.cell(row, columns["id_sim"]).value != sim_id:
            continue
        for column, value in (("desc_sim", name), ("statut", status)):
            if column in columns:
                cell = sheet.cell(row, columns[column])
                cell.value = value
                cell.data_type = "s"      # un nom commençant par « = » reste du texte, pas une formule

    output = io.BytesIO()
    book.save(output)
    return output.getvalue()
