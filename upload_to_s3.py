"""
Upload the earthquake CSV to S3 -- run this ONCE, after checking the file.

Credentials are NOT in this file. boto3 finds them on its own:
  * on your laptop: ~/.aws/credentials (set up in Session 6 with `aws configure`)
  * on Render: the AWS_* environment variables
"""

from pathlib import Path

import boto3
from botocore.exceptions import ClientError

BUCKET_NAME = "ie6600-yukez-2026"
FILE_KEY = "project2/earthquakes_2022_2025.csv"  # path inside the bucket
LOCAL_FILE = Path(__file__).parent / "data" / "earthquakes_2022_2025.csv"
REGION = "us-west-2"


def main():
    s3 = boto3.client("s3", region_name=REGION)
    local_size = LOCAL_FILE.stat().st_size

    # Skip the upload if the same file is already there (saves free-tier requests).
    try:
        existing = s3.head_object(Bucket=BUCKET_NAME, Key=FILE_KEY)
        if existing["ContentLength"] == local_size:
            print(f"Already in S3 with the same size: s3://{BUCKET_NAME}/{FILE_KEY}")
            print("Nothing uploaded.")
            return
        print("A different version is in S3; replacing it.")
    except ClientError as err:
        if err.response["Error"]["Code"] not in ("404", "NoSuchKey", "NotFound"):
            raise

    print(f"Uploading {LOCAL_FILE.name} ({local_size / 1_000_000:.1f} MB) ...")
    s3.upload_file(str(LOCAL_FILE), BUCKET_NAME, FILE_KEY)
    print(f"Done: s3://{BUCKET_NAME}/{FILE_KEY}")


if __name__ == "__main__":
    main()
