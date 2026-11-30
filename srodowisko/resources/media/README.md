# Media do badania

| Folder | Co tu trafia | W gicie? |
| --- | --- | --- |
| `filmy/` | Filmy relaksacyjne (.mp4) | **Nie** – kopiujemy ze wspólnego dysku |
| `muzyka/` | Muzyka i dźwięki natury (.mp3, .wav) | **Nie** – kopiujemy ze wspólnego dysku |
| `dzwieki/` | Krótkie dźwięki zadań: tykanie, błąd | Tak |
| `obrazki/` | Obrazki do relaksu (.jpg, .png) | Tak |

Filmy i muzyka są poza gitem, bo są duże, a repo jest publiczne (nie publikujemy plików, do których nie mamy praw). Na wspólnym dysku trzymamy ten sam układ folderów – po skopiowaniu folderu `media` do `srodowisko/resources` wszystko jest na swoim miejscu.

Zasady:

- nazwy plików bez polskich znaków i spacji, np. `relaks_las.mp4`, `muzyka_spokojna_1.mp3`, `tykanie.wav`, `blad.wav`,
- w kodzie ścieżki zawsze względne, np. `resources/media/dzwieki/blad.wav`,
- filmy o stałej, spokojnej jasności, zbliżonej do tła zadań (ciemnoszare `#323232`), bo jasność zmienia średnicę źrenicy,
- dźwięki o podobnej głośności.
