# Media do badania

Ten folder to kopia folderu **Media** ze wspólnego Dysku Google. Po `git clone` / `git pull` jest pusty:
trzeba skopiować do niego zawartość folderu Media (podfoldery `filmy`, `muzyka`, `obrazki`, `dzwieki`).

Nic z tego folderu nie trafia do gita (poza tym plikiem i pustymi folderami): repo jest publiczne,
a filmy, muzyka i obrazki są z Pexels / Pixabay i nie wolno ich rozpowszechniać w niezmienionej formie.

| Plik | Gdzie używany |
| --- | --- |
| `filmy/relaks11.mp4` | kalibracja, etap 1 (cały film, 2:51) |
| `filmy/relaks10.mp4` | kalibracja, etap 3 (cały film, 2:55) |
| `filmy/relaks4.mp4` – `relaks7.mp4` | test główny, etap 4 (po 1 min) |
| `filmy/relaks1.mp4` – `relaks3.mp4` | test główny, etap 9 (po 1 min) |
| `filmy/relaks8.mp4`, `relaks9.mp4` | nieużywane (zapasowe) |
| `obrazki/relax_nature2.jpg` + `muzyka/pianino.mp3` | test, etap 1 |
| `obrazki/relax_nature.jpg` + `muzyka/deszcz.mp3` | test, etap 7 |
| `muzyka/rzeka.mp3` | nieużywana (była w starej kalibracji) |
| `dzwieki/Blad.wav` | dźwięk błędu (Stroop, N-back, Liczby) |
| `dzwieki/Zegar.wav` | tykanie w Stroopie |

Zasady:

- ścieżki do plików są w `src/model/study.py` (filmy), `src/model/builtin_tasks.py` (obrazki i muzyka w wariantach relaksu)
  i `src/view/measurement_page_components/builtin_task_widget.py` (`SOUND_ERROR`, `SOUND_TICK`),
- nazwy plików bez polskich znaków i spacji, wielkość liter ma znaczenie,
- film lub muzyka krótsze niż etap są zapętlane; brakujący film zastępuje kropka na ekranie,
- filmy o spokojnej, stałej jasności (jasność zmienia średnicę źrenicy).
