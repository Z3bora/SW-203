# Bonus UML Diagrams (SRS v2.0 / Design v2.0)

Updated UML diagrams for the bonus: the 5 new requirements (FR-21 to FR-25) and the
refactored Flask architecture (Bonus 1A to 1D). Each diagram has two files:

- `.drawio`: the editable source. Open it in draw.io (desktop or https://app.diagrams.net).
- `.png`: the exported picture, for the reports.

The diagrams follow the code on the `Bonus` branch (`src/app.py`,
`src/controllers/bonus_controller.py`, `src/models/config_singleton.py`,
`src/models/sorting_strategy.py`, `src/models/watchlist_repository.py`).
Numbering continues from the earlier documents: SRS v1.0 has Use Case Diagrams 1 to 3,
so the new ones are 4 and 5; the Phase 3 Design Document has Sequence Diagrams 1 to 6, so
the new ones are 7 to 10.
Sequence Diagrams 1 to 6 are redrawn as v2.0 with the real Blueprint names, because the
bonus report asks for the Phase 3 sequence diagrams updated to the refactored architecture. Use case IDs follow the SRS rule UC-xx = FR-xx (UC-21 to UC-25).

## Diagrams

| Diagram | File | Shows | Requirements / patterns |
|---|---|---|---|
| Use Case Diagram 4 | `UC4_Course_Discovery_Watchlist_Credit_Load` | Student sorts offerings, manages a watchlist, checks the credit load; links to FR-01, FR-08, FR-17, FR-19 | UC/FR-21, 22, 24 |
| Use Case Diagram 5 | `UC5_Configuration_and_Health_Monitoring` | Administrator starts the app; Docker probe and GitHub Actions check health; shared configuration | FR-23, FR-25, 1A, 1B |
| Detailed Design Class Diagram v2.0 | `CD1_v2_Detailed_Design_Class_Diagram` | Phase 3 Figure 2 updated: all 13 Blueprints, every Model, the bonus pattern classes, and the entities (new: Watchlist), with a "what changed" list | 1A, 1B, 1C, 1D, FR-01 to FR-25 |
| Class Diagram: Flask Architecture & Patterns | `CD2_Flask_Architecture_and_Patterns` | Close-up of `create_app()`, the Blueprints, and the Strategy, Singleton and Repository classes, with design trade-offs | 1A, 1B, 1C, 1D |
| Sequence Diagram 1 (v2.0) | `SD1_v2_View_Course_Offerings` | Phase 3 SD-1 updated: `course_bp` replaces CourseController; `GET /courses` | 1A, 1B, FR-01 |
| Sequence Diagram 2 (v2.0) | `SD2_v2_Add_Section_To_Plan` | Phase 3 SD-2 updated: `schedule_bp` delegates to the `ScheduleController` class and `DraftSchedule` | 1A, 1B, FR-03, FR-07, FR-08 |
| Sequence Diagram 3 (v2.0) | `SD3_v2_Validate_Plan` | Phase 3 SD-3 updated: `schedule_manage_bp` runs `ScheduleValidationService` (prerequisites + conflicts) | 1A, 1B, FR-02, FR-04, FR-09, FR-10 |
| Sequence Diagram 4 (v2.0) | `SD4_v2_Save_Proposed_Schedule` | Phase 3 SD-4 updated: save through `ScheduleService` and `ScheduleRepository`, with rollback | 1A, 1B, 1C, FR-11 |
| Sequence Diagram 5 (v2.0) | `SD5_v2_Calculate_GPA` | Phase 3 SD-5 updated: `gpa_bp` with `GpaModel` and `HistoryModel` | 1A, 1B, FR-05 |
| Sequence Diagram 6 (v2.0) | `SD6_v2_Sign_In_Permission_Check` | Phase 3 SD-6 updated: `auth_bp` sign-in and the `permission_required` decorator | 1A, 1B, FR-19 |
| Sequence Diagram 7 | `SD7_App_Factory_Blueprints_Health_Check` | `create_app()` builds the app and registers the Blueprints; `GET /api/health` | 1A, 1B, FR-25 |
| Sequence Diagram 8 | `SD8_Sort_Courses_Strategy` | `GET /api/courses/sorted` picks a sort strategy; unknown key gives 400 | 1D Strategy, FR-21 |
| Sequence Diagram 9 | `SD9_Add_To_Watchlist_Repository` | `POST /api/watchlist` through `CsvWatchlistRepository`; duplicate gives 400 | 1C Repository, FR-22 |
| Sequence Diagram 10 | `SD10_Requirements_Evolution_Credit_Load` | `GET /api/credit-load` with the Singleton; OVERLOAD points to the v1.0 FR-17 waiver | 1D Singleton, FR-23, FR-24 (requirements evolution) |

## Notation

All diagrams are black and white only (no colours).

- Thick border: new in the bonus (SRS v2.0).
- Dashed border: existing v1.0 (Phase 3 design or Phase 4/5 code). `create_app()` and the
  Blueprints were already in the code before the bonus, so they are dashed.
- «framework» stereotype (class diagram): Flask framework classes.
