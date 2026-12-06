"""Pure functions: date checks, notebook parameters, Fabric row -> interface format."""
import json
from datetime import datetime

import pytest


def dates(**overrides):
    data = {"SIM_LAUNCH_DATE": "", "HORIZON_DEB": "", "HORIZON_FIN": "", "SIM_ARRETS_JSON": "[]"}
    data.update(overrides)
    return data


# --- validate_dates ---------------------------------------------------------------------------
class TestValidateDates:
    def test_all_empty_is_valid(self, app):
        assert app.validate_dates(dates()) == []

    def test_missing_keys_are_valid(self, app):
        assert app.validate_dates({}) == []

    def test_full_valid_input(self, app):
        data = dates(SIM_LAUNCH_DATE="2026-12-03", HORIZON_DEB="2026-01-01", HORIZON_FIN="2026-03-31",
                     SIM_ARRETS_JSON=json.dumps([["2026-02-01", "2026-02-05"], ["2026-02-10", "2026-02-12"]]))
        assert app.validate_dates(data) == []

    @pytest.mark.parametrize("value", ["03/12/2026", "2026-13-01", "2026-02-30", "demain", "2026-1-1"])
    def test_bad_launch_date(self, app, value):
        errors = app.validate_dates(dates(SIM_LAUNCH_DATE=value))
        assert len(errors) == 1 and errors[0].startswith("Date de lancement invalide")

    @pytest.mark.parametrize("deb,fin", [("2026-01-01", ""), ("", "2026-01-31")])
    def test_horizon_needs_both_bounds(self, app, deb, fin):
        errors = app.validate_dates(dates(HORIZON_DEB=deb, HORIZON_FIN=fin))
        assert len(errors) == 1 and "ET la date de fin" in errors[0]

    def test_horizon_end_before_start(self, app):
        errors = app.validate_dates(dates(HORIZON_DEB="2026-03-01", HORIZON_FIN="2026-02-01"))
        assert len(errors) == 1 and "antérieure" in errors[0]
        assert "01/02/2026" in errors[0] and "01/03/2026" in errors[0]      # dates shown dd/mm/yyyy

    def test_one_day_horizon_is_valid(self, app):
        assert app.validate_dates(dates(HORIZON_DEB="2026-03-01", HORIZON_FIN="2026-03-01")) == []

    def test_arrets_invalid_json(self, app):
        assert app.validate_dates(dates(SIM_ARRETS_JSON="[oops")) == ["Arrêts de production : JSON invalide."]

    def test_arrets_not_a_list(self, app):
        errors = app.validate_dates(dates(SIM_ARRETS_JSON='{"a": 1}'))
        assert errors == ["Arrêts de production : une liste de périodes est attendue."]

    def test_arret_wrong_shape(self, app):
        errors = app.validate_dates(dates(SIM_ARRETS_JSON='[["2026-01-01"]]'))
        assert errors == ["Arrêts de production : chaque période doit être [début, fin]."]

    @pytest.mark.parametrize("period", [["2026-01-01", ""], ["", "2026-01-05"], ["", ""]])
    def test_arret_incomplete(self, app, period):
        errors = app.validate_dates(dates(SIM_ARRETS_JSON=json.dumps([period])))
        assert len(errors) == 1 and "incomplète" in errors[0]

    def test_arret_end_before_start(self, app):
        errors = app.validate_dates(dates(SIM_ARRETS_JSON='[["2026-01-10", "2026-01-05"]]'))
        assert len(errors) == 1 and "précède" in errors[0]

    def test_arret_bad_date(self, app):
        errors = app.validate_dates(dates(SIM_ARRETS_JSON='[["2026-01-xx", "2026-01-05"]]'))
        assert len(errors) == 2                     # the bad date + the period now being incomplete
        assert any("Début d'un arrêt invalide" in e for e in errors)

    def test_overlapping_arrets(self, app):
        arrets = [["2026-01-01", "2026-01-10"], ["2026-01-10", "2026-01-15"]]   # bounds included: touch = overlap
        errors = app.validate_dates(dates(SIM_ARRETS_JSON=json.dumps(arrets)))
        assert len(errors) == 1 and "se chevauchent" in errors[0]

    def test_overlap_detected_whatever_the_order(self, app):
        arrets = [["2026-02-01", "2026-02-10"], ["2026-01-01", "2026-02-03"]]
        errors = app.validate_dates(dates(SIM_ARRETS_JSON=json.dumps(arrets)))
        assert len(errors) == 1 and "se chevauchent" in errors[0]

    def test_period_inside_a_longer_one(self, app):
        arrets = [["2026-01-01", "2026-01-31"], ["2026-01-05", "2026-01-06"], ["2026-01-20", "2026-01-21"]]
        errors = app.validate_dates(dates(SIM_ARRETS_JSON=json.dumps(arrets)))
        assert len(errors) == 2

    def test_adjacent_arrets_do_not_overlap(self, app):
        arrets = [["2026-01-01", "2026-01-10"], ["2026-01-11", "2026-01-15"]]
        assert app.validate_dates(dates(SIM_ARRETS_JSON=json.dumps(arrets))) == []

    def test_errors_are_cumulated(self, app):
        data = dates(SIM_LAUNCH_DATE="bad", HORIZON_DEB="2026-03-01", HORIZON_FIN="2026-02-01",
                     SIM_ARRETS_JSON='[["2026-01-10", "2026-01-05"]]')
        assert len(app.validate_dates(data)) == 3


# --- parse_integer / build_notebook_parameters --------------------------------------------------
@pytest.mark.parametrize("value,expected", [
    (30, 30), ("30", 30), (" 7 ", 7), (3.0, 3), (-2, -2), ("-2", -2), (0, 0),
])
def test_parse_integer_accepts(app, value, expected):
    assert app.parse_integer(value) == expected


@pytest.mark.parametrize("value", [3.5, "3.5", "abc", "", None, True, False, [], "1e3"])
def test_parse_integer_rejects(app, value):
    assert app.parse_integer(value) is None


def test_build_parameters_valid(app, valid_params):
    params, errors = app.build_notebook_parameters(valid_params)
    assert errors is None
    assert [p["name"] for p in params] == app.PARAMETER_NAMES            # order kept
    for p in params:
        if p["name"] in app.INTEGER_PARAMETERS:
            assert p["type"] == "Number" and isinstance(p["value"], int)
        else:
            assert p["type"] == "Text" and isinstance(p["value"], str)


def test_build_parameters_numbers_as_text_are_converted(app, valid_params):
    valid_params["HORIZON_H_DAYS"] = "28"
    params, errors = app.build_notebook_parameters(valid_params)
    assert errors is None
    assert next(p for p in params if p["name"] == "HORIZON_H_DAYS")["value"] == 28


def test_build_parameters_lists_every_missing_key(app, valid_params):
    del valid_params["LOG_LEVEL"], valid_params["SIM_DESC"]
    params, errors = app.build_notebook_parameters(valid_params)
    assert params is None
    assert errors == ["Paramètre manquant : SIM_DESC", "Paramètre manquant : LOG_LEVEL"]


def test_build_parameters_lists_every_bad_number(app, valid_params):
    valid_params.update(HORIZON_H_DAYS="abc", ADVANCE_RETREAT_DAYS=2.5)
    params, errors = app.build_notebook_parameters(valid_params)
    assert params is None
    assert len(errors) == 2
    assert errors[0].startswith("HORIZON_H_DAYS") and errors[1].startswith("ADVANCE_RETREAT_DAYS")


# --- simulation_row_to_json -----------------------------------------------------------------------
def test_row_to_json_full_row(app):
    row = {"ID_SIM": "SIM12", "DESC_SIM": "Mon scénario", "USER": "ADMIN",
           "CREDATE": datetime(2026, 11, 2, 8, 30), "DIVISION": "diva, DIVB",
           "CAPACITE": "Infinie", "MODE": "Plutard", "HORIZONDEB": "2026-01-01", "HORIZONFIN": "2026-02-01",
           "Statut": "Validé", "Params": '{"HORIZON_H_DAYS": 28}'}
    assert app.simulation_row_to_json(row) == {
        "id": "SIM12", "name": "Mon scénario", "user": "ADMIN", "created": "2026-11-02T08:30:00",
        "divisions": ["DIVA", "DIVB"], "capacityMode": "infinie", "positioning": "auplustard",
        "horizonDeb": "2026-01-01", "horizonFin": "2026-02-01", "status": "valide",
        "params": {"HORIZON_H_DAYS": 28},
    }


def test_row_to_json_defaults_for_old_rows(app):
    out = app.simulation_row_to_json({"ID_SIM": "SIM1"})
    assert out["name"] == "SIM1"                       # no description -> the ID
    assert out["divisions"] == ["ALL"]
    assert out["capacityMode"] == "finie"
    assert out["positioning"] == "auplustot"
    assert out["status"] == "brouillon"
    assert out["params"] == {}
    assert out["horizonDeb"] == "" and out["horizonFin"] == ""


@pytest.mark.parametrize("raw,expected", [
    ("DIVA;DIVB|divc/DIVE", ["DIVA", "DIVB", "DIVC", "DIVE"]),
    (" , ; ", ["ALL"]),
    ("ALL", ["ALL"]),
])
def test_row_to_json_division_separators(app, raw, expected):
    assert app.simulation_row_to_json({"ID_SIM": "SIM1", "division": raw})["divisions"] == expected


@pytest.mark.parametrize("statut,ui", [("Lancé", "brouillon"), ("En cours", "encours"),
                                       ("Validé", "valide"), ("Archivé", "archive"), ("???", "brouillon")])
def test_row_to_json_status_mapping(app, statut, ui):
    assert app.simulation_row_to_json({"ID_SIM": "SIM1", "STATUT": statut})["status"] == ui


@pytest.mark.parametrize("params", ["not json", "[1, 2]", "42"])
def test_row_to_json_bad_params_ignored(app, params):
    assert app.simulation_row_to_json({"ID_SIM": "SIM1", "PARAMS": params})["params"] == {}


# --- busy_message -----------------------------------------------------------------------------
def test_busy_message_with_start_time(app):
    msg = app.busy_message([{"status": "InProgress", "startTimeUtc": "2026-12-03T09:41:12.000Z"}])
    assert "(démarrée à 09:41 UTC)" in msg


def test_busy_message_without_start_time(app):
    assert "démarrée" not in app.busy_message([{"status": "NotStarted"}])
