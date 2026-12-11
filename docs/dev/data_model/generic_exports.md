# generic_exports

[Data model overview](README.md) · Generated with `python manage.py mermaid_model_diagrams`, do not edit by hand.

Models: [AutomatedCsvExportResult](#automatedcsvexportresult), [AutomatedPdfExportResult](#automatedpdfexportresult), [CsvExport](#csvexport), [PdfExport](#pdfexport)

## References between apps

References to:

- [wirgarten](wirgarten.md): CASCADE 2

Not referenced by other apps.

## Entity relationship diagram

```mermaid
erDiagram
    AutomatedCsvExportResult {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey export_definition FK
        ForeignKey file FK
        DateTimeField datetime
    }
    AutomatedPdfExportResult {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        ForeignKey export_definition FK
        ForeignKey file FK
        DateTimeField datetime
    }
    CsvExport {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField export_segment_id
        CharField name UK
        TextField description
        CharField separator
        CharField file_name
        ArrayField column_ids
        ArrayField custom_column_names
        ArrayField email_recipients
        CharField automated_export_cycle
        IntegerField automated_export_day
        TimeField automated_export_hour
        CharField locale
    }
    PdfExport {
        CharField id PK
        DateTimeField created_at "auto_now_add"
        DateTimeField updated_at "auto_now"
        CharField export_segment_id
        CharField name UK
        TextField description
        CharField file_name
        ArrayField email_recipients
        CharField automated_export_cycle
        IntegerField automated_export_day
        TimeField automated_export_hour
        TextField template
        BooleanField generate_one_file_for_every_segment_entry
    }
    CsvExport ||--o{ AutomatedCsvExportResult : "export_definition CASCADE"
    ExportedFile ||--o{ AutomatedCsvExportResult : "file CASCADE"
    PdfExport ||--o{ AutomatedPdfExportResult : "export_definition CASCADE"
    ExportedFile ||--o{ AutomatedPdfExportResult : "file CASCADE"
```

## Class diagram

```mermaid
classDiagram
    class AutomatedCsvExportResult {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey export_definition
        +ForeignKey file
        +DateTimeField datetime
    }
    class AutomatedPdfExportResult {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +ForeignKey export_definition
        +ForeignKey file
        +DateTimeField datetime
    }
    class CsvExport {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField export_segment_id
        +CharField name
        +TextField description
        +CharField separator
        +CharField file_name
        +ArrayField column_ids
        +ArrayField custom_column_names
        +ArrayField email_recipients
        +CharField automated_export_cycle
        +IntegerField automated_export_day
        +TimeField automated_export_hour
        +CharField locale
    }
    class PdfExport {
        +CharField id
        +DateTimeField created_at auto_now_add
        +DateTimeField updated_at auto_now
        +CharField export_segment_id
        +CharField name
        +TextField description
        +CharField file_name
        +ArrayField email_recipients
        +CharField automated_export_cycle
        +IntegerField automated_export_day
        +TimeField automated_export_hour
        +TextField template
        +BooleanField generate_one_file_for_every_segment_entry
    }
    AutomatedCsvExportResult "*" --> "1" CsvExport : export_definition CASCADE
    AutomatedCsvExportResult "*" --> "1" ExportedFile : file CASCADE
    AutomatedPdfExportResult "*" --> "1" PdfExport : export_definition CASCADE
    AutomatedPdfExportResult "*" --> "1" ExportedFile : file CASCADE
    click AutomatedCsvExportResult href "#automatedcsvexportresult"
    click AutomatedPdfExportResult href "#automatedpdfexportresult"
    click CsvExport href "#csvexport"
    click ExportedFile href "../wirgarten/#exportedfile"
    click PdfExport href "#pdfexport"
```

## Models

The relations of each model, in both directions. Kind is the on_delete behaviour, `inherits` for multi-table inheritance or `M2M` for many-to-many. Models of apps without a page are not linked.

### AutomatedCsvExportResult

| Field | References | Kind |
|---|---|---|
| export_definition | [CsvExport](#csvexport) | CASCADE |
| file | [wirgarten.ExportedFile](wirgarten.md#exportedfile) | CASCADE |

Not referenced by other models.

### AutomatedPdfExportResult

| Field | References | Kind |
|---|---|---|
| export_definition | [PdfExport](#pdfexport) | CASCADE |
| file | [wirgarten.ExportedFile](wirgarten.md#exportedfile) | CASCADE |

Not referenced by other models.

### CsvExport

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [AutomatedCsvExportResult](#automatedcsvexportresult) | export_definition | CASCADE |

### PdfExport

References no other model.

| Referenced by | Field | Kind |
|---|---|---|
| [AutomatedPdfExportResult](#automatedpdfexportresult) | export_definition | CASCADE |
