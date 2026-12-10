"""Übersetzbare Fachtexte (Gerätebefund, Messart). Wörtliche Strings, damit pyside6-lupdate sie findet."""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QLocale



def diagnosis_text(flag: str) -> str:
    return {
        "regular": QCoreApplication.translate("Texts", "Regular ECG rhythm"),
        "poor_signal": QCoreApplication.translate("Texts", "Unable to analyze (poor signal)"),
        "fast_hr": QCoreApplication.translate("Texts", "Fast heart rate"),
        "slow_hr": QCoreApplication.translate("Texts", "Slow heart rate"),
        "irregular": QCoreApplication.translate("Texts", "Irregular ECG rhythm"),
        "pvcs": QCoreApplication.translate("Texts", "Possible ventricular premature beats"),
        "heart_pause": QCoreApplication.translate("Texts", "Possible heart pause"),
        "afib": QCoreApplication.translate("Texts", "Possible atrial fibrillation"),
        "wide_qrs": QCoreApplication.translate("Texts", "Wide QRS duration"),
        "prolonged_qtc": QCoreApplication.translate("Texts", "QTc is prolonged"),
        "short_qtc": QCoreApplication.translate("Texts", "QTc is short"),
        "st_elevation": QCoreApplication.translate("Texts", "ST segment elevation"),
        "st_depression": QCoreApplication.translate("Texts", "ST segment depression"),
    }.get(flag, flag)


def electrodes_text(key: str) -> str:
    return {
        "internal": QCoreApplication.translate("Texts", "built-in electrodes"),
        "cable": QCoreApplication.translate("Texts", "cable electrodes"),
    }.get(key, QCoreApplication.translate("Texts", "unknown"))


def placement_text(key: str) -> str:
    return {
        "hand-hand": QCoreApplication.translate("Texts", "left palm – right thumb"),
        "left knee + right thumb": QCoreApplication.translate("Texts", "left knee – right thumb"),
        "abdomen + right thumb": QCoreApplication.translate("Texts", "abdomen – right thumb"),
        "below left chest + right thumb": QCoreApplication.translate("Texts", "below left chest – right thumb"),
        "both wrists": QCoreApplication.translate("Texts", "both wrists"),
        "chest": QCoreApplication.translate("Texts", "chest"),
    }.get(key, key)


def warning_text(code: str) -> str:
    kind, _, detail = code.partition(":")
    if kind == "unusual_duration":
        return QCoreApplication.translate("Texts", "Unusual recording length (%1)").replace("%1", detail)
    if kind == "duration_mismatch":
        return QCoreApplication.translate("Texts", "Sample count does not match the stated duration (%1)").replace(
            "%1", detail.replace("_", " "))
    if kind == "long_recording_without_cable":
        return QCoreApplication.translate("Texts", "5-minute recording without cable electrodes (%1)").replace(
            "%1", detail.replace("_", " "))
    return code


def user_label(slot_label: str | None) -> str:
    if slot_label is None:
        return QCoreApplication.translate("Texts", "single-user mode")
    return QCoreApplication.translate("Texts", "User %1").replace("%1", slot_label)


def person_default(label: str | None) -> str:
    return QCoreApplication.translate("Texts", "User %1").replace("%1", label or "?")


def disclaimer() -> str:
    """Hinweistext in der aktiven Sprache (Englisch = DISCLAIMER_EN, Deutsch = DISCLAIMER_DE über die Übersetzung)."""
    return QCoreApplication.translate("Texts", "Experimental software – not a medical device – not a medical diagnosis.")


def filter_text(spec) -> str:
    """Kurze, übersetzte Filterbeschreibung für Oberfläche und Bericht."""
    if spec.is_raw:
        return QCoreApplication.translate("Texts", "raw (unfiltered)")
    loc = QLocale()
    hz = lambda v: f"{loc.toString(float(v), 'g', 3)} Hz"  # noqa: E731
    parts = []
    if spec.median_baseline:
        parts.append(QCoreApplication.translate("Texts", "median baseline"))
    if spec.highpass_hz:
        parts.append(QCoreApplication.translate("Texts", "high-pass %1").replace("%1", hz(spec.highpass_hz)))
    if spec.lowpass_hz:
        parts.append(QCoreApplication.translate("Texts", "low-pass %1").replace("%1", hz(spec.lowpass_hz)))
    if spec.notch_hz:
        parts.append(QCoreApplication.translate("Texts", "mains filter %1").replace("%1", hz(spec.notch_hz)))
    if spec.smooth_samples > 1:
        parts.append(QCoreApplication.translate("Texts", "smoothing %1 samples").replace("%1", str(spec.smooth_samples)))
    return ", ".join(parts) + " · " + QCoreApplication.translate("Texts", "zero-phase")


def trademark() -> str:
    """Marken-Hinweis in der aktiven Sprache."""
    return QCoreApplication.translate(
        "Texts",
        "“Checkme”, “Pulsebit” and “ViHealth” are trademarks of their respective owners. This project is independent "
        "and has no affiliation whatsoever with the trademark owners or manufacturers; it is not endorsed or reviewed "
        "by them.")


# ---------------------------------------------------------------- Automatische Analyse (Hinweise, keine Diagnose)


def analysis_title() -> str:
    return QCoreApplication.translate("Texts", "Automatic analysis – hint, not a diagnosis")


def hint_text(code: str) -> str:
    return {
        "irregular_rhythm_af_suspected": QCoreApplication.translate(
            "Texts", "Irregular rhythm – pattern compatible with atrial fibrillation"),
        "bradycardia": QCoreApplication.translate("Texts", "Slow heart rate"),
        "tachycardia": QCoreApplication.translate("Texts", "Fast heart rate"),
        "premature_beats": QCoreApplication.translate("Texts", "Premature beats"),
        "no_rhythm_abnormality_detected": QCoreApplication.translate("Texts", "No rhythm abnormality detected"),
    }.get(code, code)


def quality_text(reason: str) -> str:
    return {
        "flat_line": QCoreApplication.translate("Texts", "flat line"),
        "clipping": QCoreApplication.translate("Texts", "signal clipped"),
        "too_few_beats": QCoreApplication.translate("Texts", "too few beats"),
        "implausible_rr": QCoreApplication.translate("Texts", "implausible beat intervals"),
        "inconsistent_beats": QCoreApplication.translate("Texts", "beat shapes inconsistent"),
        "noisy": QCoreApplication.translate("Texts", "noisy signal"),
        "quality_check_failed": QCoreApplication.translate("Texts", "quality check failed"),
    }.get(reason, reason)


def quality_summary(q) -> str:
    if q.ok:
        return QCoreApplication.translate("Texts", "signal quality sufficient")
    return QCoreApplication.translate("Texts", "signal quality insufficient: %1").replace(
        "%1", ", ".join(quality_text(r) for r in q.reasons))


def hints_summary(result) -> str:
    """Hinweise einer Engine als Text (mit Anzahl bei Extrasystolen)."""
    if not result.quality.ok:
        return QCoreApplication.translate("Texts", "no rhythm assessment (signal quality)")
    out = []
    for h in result.hints:
        t = hint_text(h.code)
        if h.code == "premature_beats" and h.detail.get("count"):
            t += f" ({h.detail['count']})"
        out.append(t)
    return "; ".join(out)


# ---------------------------------------------------------------- Notizen (Symptome, Situation)


def note_tag_text(key: str) -> str:
    return {
        "palpitations": QCoreApplication.translate("Texts", "palpitations / skipped beats"),
        "racing_heart": QCoreApplication.translate("Texts", "racing heart"),
        "dizziness": QCoreApplication.translate("Texts", "dizziness"),
        "chest_pain": QCoreApplication.translate("Texts", "chest pain / pressure"),
        "shortness_of_breath": QCoreApplication.translate("Texts", "shortness of breath"),
        "at_rest": QCoreApplication.translate("Texts", "at rest"),
        "after_exercise": QCoreApplication.translate("Texts", "after exercise"),
        "after_medication": QCoreApplication.translate("Texts", "after medication"),
        "routine_check": QCoreApplication.translate("Texts", "routine check"),
    }.get(key, key)


def note_text(note) -> str:
    """Schlagworte und Text einer Notiz in einer Zeile."""
    parts = [", ".join(note_tag_text(t) for t in note.tags)] if note.tags else []
    if note.text:
        parts.append(note.text)
    return " – ".join(parts)

