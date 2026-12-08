import sys
import pandas as pd

def load_file(path):
    if path.endswith(".xlsx"):
        return pd.read_excel(path)
    elif path.endswith(".tsv"):
        return pd.read_csv(path, sep="\t", encoding="utf-8-sig", decimal=",")
    elif path.endswith(".csv"):
        return pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig", decimal=",")
    else:
        return None

def extract_eye_tracker_sensors_data(df):
    columns = ["Sensor", "Recording timestamp", "Pupil diameter left", "Pupil diameter right",
               "Gaze point X", "Gaze point Y", "Validity left", "Validity right"]

    missing_columns = []

    for column in columns:
        if column not in df.columns:
            missing_columns.append(column)

    if missing_columns:
        print(f"Blad: Brakujace kolumny: {missing_columns}")
        return None

    eye_tracker_sensors = df[df["Sensor"] == "Eye Tracker"].copy()
    # Usuwamy kolumne Sensor, sprawdzalismy ja wczesniej tylko po to by bledu gdzies dalej nie rzucilo, ale jej nie analizujemy
    eye_tracker_sensors = eye_tracker_sensors[columns[1:]]

    return eye_tracker_sensors

def get_recording_summary(df):
    participant_name = df["Participant name"].dropna().iloc[0]
    recording_name = df["Recording name"].dropna().iloc[0]
    recording_start_time = df["Recording start time"].dropna().iloc[0]
    recording_duration = df["Recording duration"].dropna().iloc[0]

    return {
        "Uczestnik": participant_name,
        "Nazwa nagrania": recording_name,
        "Godzina rozpoczęcia nagrania": recording_start_time,
        "Czas trwania nagrania (ms)": recording_duration
    }

def get_recording_start_epoch_ms(df):
    if "Recording date UTC" not in df.columns or "Recording start time UTC" not in df.columns:
        print("Blad: Brak kolumn UTC w pliku Tobii")
        return None

    recording_date = df["Recording date UTC"].dropna().iloc[0]
    recording_time = df["Recording start time UTC"].dropna().iloc[0]

    # errors="coerce" zmienia tekst w NaN
    recording_date = pd.to_datetime(recording_date, dayfirst=True, errors="coerce")

    if pd.isna(recording_date):
        print("Blad: Nieprawidlowa data rozpoczecia nagrania UTC")
        return None

    # errors="coerce" zmienia tekst w NaN
    recording_start = pd.to_datetime(f"{recording_date.strftime('%Y-%m-%d')} {recording_time}", errors="coerce")

    if pd.isna(recording_start):
        print("Blad: Nieprawidlowa godzina rozpoczecia nagrania UTC")
        return None

    recording_start = recording_start.tz_localize("UTC")

    return int(recording_start.value // 1_000_000)

def get_time_summary(df):
    # errors="coerce" zmienia tekst w NaN, a dropna() usuwa wszystkie NaN'y
    recording_timestamps = pd.to_numeric(df["Recording timestamp"], errors="coerce").dropna()

    # Potrzebujemy minimum dwoch znacznikow czasu, zeby obliczyc odstep miedzy nimi
    if len(recording_timestamps) < 2:
        print("Blad: Zbyt malo danych do obliczenia czestotliwosci")
        return None

    # Obliczamy roznice miedzy elementem n+1 a n, usuwamy NaN'y i niedodatnie wartosci
    differences = recording_timestamps.diff().dropna()
    differences = differences[differences > 0]

    if differences.empty:
        print("Blad: Nie mozna obliczyc odstepu miedzy probkami")
        return None

    # Liczymy mediane, bo pojedyncza przerwa nam jej nie popsuje, a srednia moze popsuc
    median_interval = differences.median()

    return {
        "Pierwsza probka (ms)": recording_timestamps.iloc[0],
        "Ostatnia probka (ms)": recording_timestamps.iloc[-1],
        "Mediana odstepu (ms)": median_interval,
        "Czestotliwosc probkowania (Hz)": 1000 / median_interval
    }

def get_eye_data_summary(df):
    total = len(df)

    # Zabezpieczenie dla etapu, w ktorym nie znaleziono zadnych probek (gdyby ktos szybko go skonczyl przez Esc)
    if total == 0:
        return {
            "Srednia srednica lewej zrenicy (mm)": None,
            "Srednia srednica prawej zrenicy (mm)": None,
            "Brakujace pomiary lewego oka": 0,
            "Brakujace pomiary prawego oka": 0,
            "Brakujace pomiary lewego oka (%)": None,
            "Brakujace pomiary prawego oka (%)": None,
            "Prawidlowe pomiary lewego oka": 0,
            "Nieprawidlowe pomiary lewego oka": 0,
            "Prawidlowe pomiary prawego oka": 0,
            "Nieprawidlowe pomiary prawego oka": 0,
            "Poprawne pomiary lewego oka (%)": None,
            "Poprawne pomiary prawego oka (%)": None,
            "Brakujace punkty spojrzenia": 0,
            "Brakujace punkty spojrzenia (%)": None,
            "Kompletne punkty spojrzenia": 0,
            "Kompletne punkty spojrzenia (%)": None
        }

    left_pupil_diameter = df["Pupil diameter left"]
    right_pupil_diameter = df["Pupil diameter right"]

    left_mean = left_pupil_diameter.mean()
    right_mean = right_pupil_diameter.mean()

    left_missing = left_pupil_diameter.isna().sum()
    right_missing = right_pupil_diameter.isna().sum()

    left_missing_percentage = left_missing / total * 100
    right_missing_percentage = right_missing / total * 100

    left_valid = (df["Validity left"] == "Valid").sum()
    left_invalid = (df["Validity left"] == "Invalid").sum()

    right_valid = (df["Validity right"] == "Valid").sum()
    right_invalid = (df["Validity right"] == "Invalid").sum()

    left_valid_percentage = left_valid / total * 100
    right_valid_percentage = right_valid / total * 100

    gaze_missing = df[["Gaze point X", "Gaze point Y"]].isna().any(axis=1).sum()
    gaze_missing_percentage = gaze_missing / total * 100

    gaze_complete = total - gaze_missing
    gaze_complete_percentage = gaze_complete / total * 100

    return {
        "Srednia srednica lewej zrenicy (mm)": left_mean,
        "Srednia srednica prawej zrenicy (mm)": right_mean,
        "Brakujace pomiary lewego oka": left_missing,
        "Brakujace pomiary prawego oka": right_missing,
        "Brakujace pomiary lewego oka (%)": left_missing_percentage,
        "Brakujace pomiary prawego oka (%)": right_missing_percentage,
        "Prawidlowe pomiary lewego oka": left_valid,
        "Nieprawidlowe pomiary lewego oka": left_invalid,
        "Prawidlowe pomiary prawego oka": right_valid,
        "Nieprawidlowe pomiary prawego oka": right_invalid,
        "Poprawne pomiary lewego oka (%)": left_valid_percentage,
        "Poprawne pomiary prawego oka (%)": right_valid_percentage,
        "Brakujace punkty spojrzenia": gaze_missing,
        "Brakujace punkty spojrzenia (%)": gaze_missing_percentage,
        "Kompletne punkty spojrzenia": gaze_complete,
        "Kompletne punkty spojrzenia (%)": gaze_complete_percentage
    }

def load_stages(path):
    stages = pd.read_csv(path, sep=",", encoding="utf-8-sig")

    columns = ["start_epoch_ms", "end_epoch_ms"]

    missing_columns = []

    for column in columns:
        if column not in stages.columns:
            missing_columns.append(column)

    if missing_columns:
        print(f"Blad: Brakujace kolumny w pliku etapow: {missing_columns}")
        return None

    if stages.empty:
        print("Blad: Plik etapow nie zawiera danych")
        return None

    for column in columns:
        stages[column] = pd.to_numeric(stages[column], errors="coerce")

    if stages[columns].isna().any().any():
        print("Blad: Nieprawidlowe timestampy w pliku etapow")
        return None

    if (stages["end_epoch_ms"] <= stages["start_epoch_ms"]).any():
        print("Blad: Koniec etapu musi byc pozniejszy od jego poczatku")
        return None

    return stages

def get_stage_sheet_name(stage, index):
    stage_name = stage["stage_name"]

    if pd.isna(stage_name):
        stage_name = "Etap"

    sheet_name = f"Etap {index} - {stage_name}"

    # Excel zabrania uzywania tych znakow w nazwach arkuszy
    for character in ['\\', '/', '*', '?', '[', ']', ':']:
        sheet_name = sheet_name.replace(character, "-")

    # Nazwa arkusza moze miec maksymalnie 31 znakow
    return sheet_name[:31]

def split_eye_data_by_stages(eye_data, stages, recording_start_epoch_ms):
    recording_timestamps = pd.to_numeric(eye_data["Recording timestamp"], errors="coerce")

    stage_results = []

    for index, (_, stage) in enumerate(stages.iterrows(), start=1):
        start_epoch_ms = int(stage["start_epoch_ms"])
        end_epoch_ms = int(stage["end_epoch_ms"])

        # Przeliczamy czas rozpoczecia i zakonczenia etapu na czas wzgledny Tobii
        start_recording_ms = start_epoch_ms - recording_start_epoch_ms
        end_recording_ms = end_epoch_ms - recording_start_epoch_ms

        # Wybieramy probki znajdujace sie w przedziale [start, end)
        mask = ((recording_timestamps >= start_recording_ms) & (recording_timestamps < end_recording_ms))

        stage_data = eye_data.loc[mask].copy()
        stage_data = stage_data.sort_values("Recording timestamp").reset_index(drop=True)

        # Przygotowujemy podstawowe informacje o etapie
        stage_summary = {
            "Czesc": stage.get("part"),
            "Numer etapu": stage.get("stage"),
            "Nazwa etapu": stage.get("stage_name"),
            "Typ etapu": stage.get("label"),
            "Wynik (%)": stage.get("score_pct"),
            "Prog (%)": stage.get("threshold_pct"),
            "Przerwano": stage.get("aborted"),
            "Notatka": stage.get("note"),
            "Poczatek etapu (ms od startu Tobii)": start_recording_ms,
            "Koniec etapu (ms od startu Tobii)": end_recording_ms,
            "Liczba probek": len(stage_data)
        }

        # Obliczamy statystyki czasowe etapu
        time_summary = get_time_summary(stage_data)

        # Jezeli etap zawiera mniej niz dwie probki, nie mozemy obliczyc czestotliwosci
        if time_summary is None:
            # errors="coerce" zmienia tekst w NaN, a dropna() usuwa wszystkie NaN'y
            timestamps = pd.to_numeric(stage_data["Recording timestamp"], errors="coerce").dropna()

            if timestamps.empty:
                first_sample = None
                last_sample = None
            else:
                first_sample = timestamps.iloc[0]
                last_sample = timestamps.iloc[-1]

            time_summary = {
                "Pierwsza probka (ms)": first_sample,
                "Ostatnia probka (ms)": last_sample,
                "Mediana odstepu (ms)": None,
                "Czestotliwosc probkowania (Hz)": None
            }

        stage_summary.update(time_summary)
        stage_summary.update(get_eye_data_summary(stage_data))

        sheet_name = get_stage_sheet_name(stage, index)

        stage_results.append({
            "sheet_name": sheet_name,
            "data": stage_data,
            "summary": stage_summary
        })

        print(f"Etap {index}: {stage.get('stage_name')} - znaleziono {len(stage_data)} probek")

    return stage_results

def save_results(eye_data, summary, path, stage_results=None):
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        summary_df = pd.DataFrame(list(summary.items()), columns=["Parametr", "Wartosc"])

        summary_df.to_excel(writer, sheet_name="Podsumowanie", index=False)

        worksheet = writer.sheets["Podsumowanie"]

        worksheet.column_dimensions["A"].width = 40
        worksheet.column_dimensions["B"].width = 20

        worksheet.freeze_panes = "A2"

        eye_data.to_excel(writer, sheet_name="Dane oczu", index=False)

        worksheet = writer.sheets["Dane oczu"]

        worksheet.auto_filter.ref = worksheet.dimensions

        for column in worksheet.columns:
            max_length = max(len(str(cell.value or "")) for cell in column)
            worksheet.column_dimensions[column[0].column_letter].width = max_length

        worksheet.freeze_panes = "A2"

        # Zapisywanie podsumowania i danych poszczegolnych etapow
        if stage_results is not None:
            stage_summary = pd.DataFrame([result["summary"] for result in stage_results])

            stage_summary.to_excel(writer, sheet_name="Podsumowanie etapow", index=False)

            worksheet = writer.sheets["Podsumowanie etapow"]

            worksheet.auto_filter.ref = worksheet.dimensions

            for column in worksheet.columns:
                max_length = max(len(str(cell.value or "")) for cell in column)
                worksheet.column_dimensions[column[0].column_letter].width = max_length

            worksheet.freeze_panes = "A2"

            # Zapisujemy dane kazdego etapu w osobnym arkuszu
            for result in stage_results:
                stage_data = result["data"]
                sheet_name = result["sheet_name"]

                stage_data.to_excel(writer, sheet_name=sheet_name, index=False)

                worksheet = writer.sheets[sheet_name]

                worksheet.auto_filter.ref = worksheet.dimensions

                for column in worksheet.columns:
                    max_length = max(len(str(cell.value or "")) for cell in column)
                    worksheet.column_dimensions[column[0].column_letter].width = max_length

                worksheet.freeze_panes = "A2"

    print(f"Wyniki zostaly zapisane w pliku: {path}")

def main():
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Uzycie: python glasses.py sciezka/do/pliku/z/rozszerzeniem [sciezka/do/pliku/etapow.csv]")
        return 1

    df = load_file(sys.argv[1])

    if df is None:
        print("Blad: Nieprawidlowe rozszerzenie pliku")
        return 1

    if df.empty:
        print("Blad: Plik nie zawiera danych")
        return 1

    eye_data = extract_eye_tracker_sensors_data(df)

    if eye_data is None:
        return 1

    summary = get_recording_summary(df)

    time_summary = get_time_summary(eye_data)

    if time_summary is None:
        return 1

    summary.update(time_summary)
    summary.update(get_eye_data_summary(eye_data))

    # Jezeli podano drugi argument, dzielimy dane na etapy
    stage_results = None

    if len(sys.argv) == 3:
        stages = load_stages(sys.argv[2])

        if stages is None:
            return 1

        recording_start_epoch_ms = get_recording_start_epoch_ms(df)

        if recording_start_epoch_ms is None:
            return 1

        stage_results = split_eye_data_by_stages(eye_data, stages, recording_start_epoch_ms)

        if all(result["data"].empty for result in stage_results):
            print("Ostrzezenie: Zaden etap nie zawiera probek. Sprawdz, czy oba pliki dotycza tego samego nagrania.")

    path = sys.argv[1].rsplit(".", 1)[0] + "_analysis.xlsx"
    save_results(eye_data, summary, path, stage_results)

    return 0

if __name__ == "__main__":
    sys.exit(main())