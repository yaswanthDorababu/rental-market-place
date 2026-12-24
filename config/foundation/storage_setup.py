import os
import time

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError


def main():
    client = boto3.client(
        "s3",
        endpoint_url=os.environ["AWS_S3_ENDPOINT_URL"],
        region_name=os.environ["AWS_S3_REGION_NAME"],
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
    )
    bucket_name = os.environ["AWS_STORAGE_BUCKET_NAME"]
    deadline = time.monotonic() + 60

    while True:
        try:
            client.head_bucket(Bucket=bucket_name)
            return
        except EndpointConnectionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(2)
        except ClientError as error:
            status_code = error.response["ResponseMetadata"]["HTTPStatusCode"]
            if status_code != 404:
                raise
            client.create_bucket(Bucket=bucket_name)
            return


if __name__ == "__main__":
    main()
