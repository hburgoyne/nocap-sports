# Backups

Supabase's free plan keeps no backups that we can restore, and a past day's inputs cannot be downloaded again. So [scripts/backup.py](../scripts/backup.py) copies everything we could not make again to a private bucket on AWS, four times a day.

| What | How long it is kept |
|---|---|
| Every file of the [private archive](../HANDOFF.md#the-archive-of-inputs), checked against the hash in its name | for good |
| Every row of our database tables, usage and feedback included | 90 days, because it holds emails |
| The code, the live record, and the ratings, with their git history | 90 days of copies. Each holds the whole history of the code and the record |

- **Complete means checked.** AWS refuses a file that arrives damaged. Then the job compares the bucket with the manifest and with the archive's own list, and only then writes `latest.json`. If that is over 24 hours old, [AWS warns us](monitoring.md).
- **The bucket** is encrypted, closed to the public, and keeps replaced files for 90 days ([infra/nocap-backups.yml](../infra/nocap-backups.yml)). The backup job can add and read, but not delete.
- **No AWS key is stored.** GitHub signs a note saying that the job runs on `main` of this repository, and AWS lets it in for an hour. The note names the repository by number as well as name, because GitHub does so for repositories made after July 15, 2026. The hourly checks cannot use this, and can read only `latest.json`.
- **If someone asks us to delete their email,** it leaves the backups after 90 days for `days/`, and up to 90 more for its replaced version.
- **Supabase's own settings are not copied:** keys, and signed-in users, of which we have none. The tables' rules are in `supabase/migrations`.

## The weekly drill

A backup that nobody has restored is a guess. Each Sunday "Restore drill" uses the backup alone, without Supabase's key:

1. It brings back every file and checks its hash.
2. It builds a new database from our migrations, loads every row, exports it again, and compares.
3. For each league whose ratings come from archived files alone (`LEAGUES` in [scripts/drill.py](../scripts/drill.py)), it takes the last daily run at least two days old. With the code and the inputs as they were then, and the network off, it predicts again. Every number must match the live record.

It fails if anything differs, and GitHub emails us.

## Setting it up

1. An administrator creates the stack `nocap-backups` from `infra/nocap-backups.yml`, in us-east-1. If IAM already lists GitHub under Identity providers, choose "already there".
2. Save the stack's two outputs as the GitHub secrets `AWS_BACKUP_ROLE` and `AWS_BACKUP_BUCKET`.
3. Apply `supabase/migrations/20270102181933_create_export_tables.sql`.
4. Run "Backup", then "Restore drill", by hand.

## Restoring for real

`python scripts/backup.py restore backup/` needs `BACKUP_BUCKET` and an AWS sign-in that can read it. Then:

- **The archive:** upload `backup/inputs/` to the bucket `inputs`, with the same names.
- **The tables:** run the migrations in a new project, then load `tables.json` as `tables` in `scripts/drill.py` does.
- **The code and branches:** `git clone backup/code.bundle`.
- **An older day:** `days/<time>/manifest.json` lists what each backup held.
