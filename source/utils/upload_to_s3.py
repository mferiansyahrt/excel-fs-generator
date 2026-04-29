import os
import requests
import time
import boto3
from typing import Dict, Any
from datetime import datetime
import hashlib
from datetime import datetime
from loguru import logger
import re

def logging(func):
    def wrapper(*args, **kwargs):
        logger.info(f"Calling function {func.__name__}")
        result = func(*args, **kwargs)
        logger.info(f"Function {func.__name__} completed")
        return result
    return wrapper

@logging
def upload_to_s3(file_path, bucket_name, s3_path, aws_access_key_id, aws_secret_access_key, endpoint_url):
    # Initialize boto3 session
    session = boto3.Session(
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    s3 = session.client('s3', endpoint_url=endpoint_url)

    # Upload file to S3
    s3.upload_file(file_path, bucket_name, s3_path)


def upload_image_to_s3(filename,image_path):
    start_time = time.time()

    try:
        # Set the timeout (in seconds)
        
        output_file_csv = image_path
        s3_folder = "image_gen_gemini"
        s3_path_csv = f"{s3_folder}/{filename}"

        # Upload DOCX to S3

        upload_to_s3(
            file_path=output_file_csv,
            bucket_name='datalake',
            s3_path=s3_path_csv,
            aws_access_key_id='1BSNCG57UHZGSO4J5CDG',
            aws_secret_access_key='bUlft9gVqNQIuLpWAkwvBpV0WioR10qr1CgTTENy',
            endpoint_url='http://192.168.180.99:8000'
        )
        s3_link_csv = f"https://asura-s3.ebdesk.com/datalake/{s3_path_csv}"

        '''
        upload_to_s3(
            file_path=output_file_csv,
            bucket_name='ebresearch',
            s3_path=s3_path_csv,
            aws_access_key_id='2CC2HM5HD35119T6134U',
            aws_secret_access_key='wHL18GmtwYJeiBIUD0I1paUul6cIF1RQgMBU5weA',
            endpoint_url='http://192.168.180.99:8000'
        )

        s3_link_csv = f"https://asura-s3.ebdesk.com/ebresearch/{s3_path_csv}"
        '''

        end_time = time.time()
        elapsed_time = end_time - start_time
        print(f"Elapsed time: {elapsed_time}")
        logger.info(s3_link_csv)
        return s3_link_csv
    except requests.exceptions.Timeout:
        logger.warning("Error: The request timed out.")
        return None
    except requests.exceptions.RequestException as e:
        logger.warning("Error:", e)
        return None
    except Exception as e:
        logger.warning(f'An error of {e} has occured')
        return None

@logging
def download_image_from_s3(filename, save_path, bucket_name, endpoint_url, aws_access_key_id, aws_secret_access_key):
    try:
        s3 = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
        )

        s3.download_file(bucket_name, filename, save_path)
        return save_path

    except Exception as e:
        logger.warning(f"Error downloading file: {e}")
        return None

def download_image_s3(s3_url,save_local_path):
    filename = re.search(r"[^/]+$", s3_url).group(0)

    def generate_id_created_at(created_at):
        combined = f"{created_at}".encode('utf-8')
        hash_obj = hashlib.md5(combined)

        return hash_obj.hexdigest()

    created_at_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    file_id = generate_id_created_at(created_at_str)

    logger.info(f'Filename from user : {filename}')

    filename_save = f'{file_id}_{filename}'

    logger.info(f'Filename to save : {filename}')

    s3_folder_name = 'agent' #sebelumnya image_gen_gemini

    full_s3_path = f"{s3_folder_name}/{filename}"

    save_path = f'{save_local_path}/{filename_save}'

    return download_image_from_s3(
        filename=full_s3_path,
        save_path=save_path,
        bucket_name="fusion", # sebelumnya datalake
        endpoint_url="http://192.168.180.99:8000",
        aws_access_key_id="1BSNCG57UHZGSO4J5CDG",
        aws_secret_access_key="bUlft9gVqNQIuLpWAkwvBpV0WioR10qr1CgTTENy",
    )

@logging
def upload_pdf_to_s3(path,filename):
    start_time = time.time()

    try:
        # Set the timeout (in seconds)
        
        #unique_filename = f"daily_brief_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        #output_file_docx = f"/home/feri/workspace/{filename}"  # Filepath di local
        output_file_docx = path
        s3_folder = "action-detail-cw-campaign"
        s3_path_docx = f"{s3_folder}/{filename}"

        # Upload DOCX to S3

        upload_to_s3(
            file_path=output_file_docx,
            bucket_name='datalake',
            s3_path=s3_path_docx,
            aws_access_key_id='1BSNCG57UHZGSO4J5CDG',
            aws_secret_access_key='bUlft9gVqNQIuLpWAkwvBpV0WioR10qr1CgTTENy',
            endpoint_url='http://192.168.180.99:8000'
        )

        s3_link_docx = f"https://asura-s3.stellardata.ai/datalake/{s3_path_docx}"
        #os.remove(output_file_docx)

        end_time = time.time()
        elapsed_time = end_time - start_time
        print(f"Elapsed time: {elapsed_time}")
        print(s3_link_docx)
        return s3_link_docx
    except requests.exceptions.Timeout:
        print("Error: The request timed out.")
        return None
    except requests.exceptions.RequestException as e:
        print("Error:", e)
        return None
    except Exception as e:
        logger.warning(f'An error of {e} has occured')
        return None

@logging
def upload_profile_pdf_to_s3(path,filename):
    start_time = time.time()

    try:
        # Set the timeout (in seconds)
        
        output_file_docx = path
        s3_folder = "profiling-detail-cw-campaign"
        s3_path_docx = f"{s3_folder}/{filename}"

        # Upload DOCX to S3
        upload_to_s3(
            file_path=output_file_docx,
            bucket_name='datalake',
            s3_path=s3_path_docx,
            aws_access_key_id='1BSNCG57UHZGSO4J5CDG',
            aws_secret_access_key='bUlft9gVqNQIuLpWAkwvBpV0WioR10qr1CgTTENy',
            endpoint_url='http://192.168.180.99:8000'
        )

        s3_link_docx = f"https://asura-s3.stellardata.ai/datalake/{s3_path_docx}"
        #os.remove(output_file_docx)

        end_time = time.time()
        elapsed_time = end_time - start_time
        print(f"Elapsed time: {elapsed_time}")
        logger.success(s3_link_docx)
        return s3_link_docx
    except requests.exceptions.Timeout:
        print("Error: The request timed out.")
        return None
    except requests.exceptions.RequestException as e:
        print("Error:", e)
        return None
    except Exception as e:
        logger.warning(f'An error of {e} has occured')
        return None

@logging
def upload_fs_to_s3(path,filename):
    start_time = time.time()

    try:
        # Set the timeout (in seconds)
        
        output_file_docx = path
        s3_folder = "fs_nickel_smelter_maluku_utara"
        s3_path_docx = f"{s3_folder}/{filename}"

        # Upload DOCX to S3
        upload_to_s3(
            file_path=output_file_docx,
            bucket_name='datalake',
            s3_path=s3_path_docx,
            aws_access_key_id='1BSNCG57UHZGSO4J5CDG',
            aws_secret_access_key='bUlft9gVqNQIuLpWAkwvBpV0WioR10qr1CgTTENy',
            endpoint_url='http://192.168.180.99:8000'
        )

        s3_link_docx = f"https://asura-s3.stellardata.ai/datalake/{s3_path_docx}"
        #os.remove(output_file_docx)

        end_time = time.time()
        elapsed_time = end_time - start_time
        print(f"Elapsed time: {elapsed_time}")
        logger.success(s3_link_docx)
        return s3_link_docx
    except requests.exceptions.Timeout:
        print("Error: The request timed out.")
        return None
    except requests.exceptions.RequestException as e:
        print("Error:", e)
        return None
    except Exception as e:
        logger.warning(f'An error of {e} has occured')
        return None

if __name__ == "__main__":
    path = '/home/feri/workspace/book-generator/source/fs_nikel_smelter_malut/provinsi_maluku_utara/full_book_claude.docx'
    filename = 'FS_nickel_smelter_malut.docx'

    # path = '/home/feri/workspace/book-generator/source/fs_nikel_smelter_malut/provinsi_maluku_utara/full_book_claude.pdf'
    # filename = 'FS_nickel_smelter_malut.pdf'

    path = '/home/feri/workspace/book-generator/source/fs_nikel_smelter_malut/provinsi_maluku_utara/Nickel_Smelter_Model_V2.xlsx'
    filename = 'FS_nickel_smelter_malut.xlsx'

    p = upload_fs_to_s3(path,filename)

    print(p)