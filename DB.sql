I’ll locate the SQL or result-data source and the page that renders it, then add the requested fields in the existing pattern.

Find files matching `**/*.{sql,SQL,sqlite,db}`

Search for `(?i)(crew|event grade|position|event)`

Read 
Completed with input: {
  "path": "/home/toby-owen/.config/Code/agentSessionData/ba7650ef-8e5b-421b-8c0d-802746a603a6/attachments/3a8feb3a-4070-4c79-9004-aed837ced1c4/file_Untitled-1.txt"
}

Read , lines 1 to 200
Completed with input: {
  "path": "/home/toby-owen/Coding/git/RSVC-Website-UK/pages/Results.html",
  "view_range": [
    1,
    200
  ]
}

Search for `CREATE TABLE|INSERT INTO|SELECT .* FROM|sqlite|sql`

Read , lines 1 to 200
Completed with input: {
  "path": "/home/toby-owen/Coding/git/RSVC-Website-UK/Readme.txt",
  "view_range": [
    1,
    200
  ]
}

Ask User
Completed with input: {
  "message": "I found no SQL file or existing database/schema in the workspace, and the attached Untitled-1 file is empty. Please attach or paste the SQL file you want updated, and confirm whether the values should be added as columns to a table or as sample INSERT rows.",
  "requestedSchema": {
    "properties": {
      "source": {
        "type": "string",
        "title": "SQL source",
        "description": "Paste the SQL or specify the attached file name you mean."
      },
      "mode": {
        "type": "string",
        "title": "How to add the fields",
        "enum": [
          "Columns in an existing table",
          "INSERT sample data rows"
        ],
        "default": "Columns in an existing table"
      }
    }
  }
}

Create a results table like this:

```sql
CREATE TABLE results (
    id INTEGER PRIMARY KEY,
    crew TEXT NOT NULL,
    event TEXT NOT NULL,
    event_grade TEXT,
    position INTEGER
);
```