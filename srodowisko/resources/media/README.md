# Media do badania

Ten folder to kopia folderu **Media** ze wspólnego Dysku Google. Po `git clone` / `git pull` jest pusty:
trzeba skopiować do niego zawartość folderu Media (podfoldery `filmy`, `muzyka`, `obrazki`, `dzwieki`).

Nic z tego folderu nie trafia do gita (poza tym plikiem i pustymi folderami): repo jest publiczne,
a filmy, muzyka i obrazki są z Pexels / Pixabay i nie wolno ich rozpowszechniać w niezmienionej formie.

| Plik | Gdzie używany |
| --- | --- |
| `filmy/relaks1.mp4`, `relaks2.mp4`, `relaks3.mp4` | kalibracja, etap 1 (po 1 min) |
| `filmy/relaks4.mp4` – `relaks7.mp4` | test główny, etap 4 (po 1 min) |
| `filmy/relaks8.mp4` – `relaks10.mp4` | test główny, etap 8 (po 1 min) |
| `filmy/relaks11.mp4` | zapasowy |
| `obrazki/relax_nature.jpg` | kalibracja etap 3, test etap 7 |
| `obrazki/relax_nature2.jpg` | test etap 1 |
| `muzyka/rzeka.mp3` | kalibracja, etap 3 |
| `muzyka/pianino.mp3` | test, etap 1 |
| `muzyka/deszcz.mp3` | test, etap 7 |
| `dzwieki/Blad.wav` | dźwięk błędu (Stroop, N-back, Liczby) |
| `dzwieki/Zegar.wav` | tykanie w Stroopie |

Zasady:

- ścieżki do plików są w `src/model/study.py` (filmy), `src/model/builtin_tasks.py` (obrazki i muzyka w wariantach relaksu)
  i `src/view/measurement_page_components/builtin_task_widget.py` (`SOUND_ERROR`, `SOUND_TICK`),
- nazwy plików bez polskich znaków i spacji, wielkość liter ma znaczenie,
- film lub muzyka krótsze niż etap są zapętlane; brakujący film zastępuje kropka na ekranie,
- filmy o spokojnej, stałej jasności (jasność zmienia średnicę źrenicy).
