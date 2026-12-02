# Member 3 – OCI setup

1. Create an eligible OCI Compute VM. Confirm current Always Free shape eligibility and regional capacity in your tenancy.
2. SSH using keys. Install Docker Engine and Docker Compose for the VM's Linux distribution using official Docker instructions.
3. Clone the repository and upload Olist CSVs into `data/raw/`.
4. Copy `.env.example` to `.env`; run `docker compose up --build -d`.
5. Run initial processing: `docker compose exec api python -m member3_cloud_dataops.pipeline --force`.
6. Add cron using `crontab -e`:
   `*/2 * * * * /home/opc/o-list_ecom_repo/member3_cloud_dataops/scheduler.sh`
7. Test API: `curl http://localhost:8000/health`; open `/docs` and dashboard port 8501.
8. Restrict inbound ports 8000/8501 to team IPs. Never commit cloud credentials or expose instance metadata through an unauthenticated endpoint.

The pipeline records each scheduled run in SQLite and logs. Preprocessing and EDA run every time; model training is skipped when the input files are unchanged.
