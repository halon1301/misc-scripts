#!/usr/bin/python3

'''
' pyElasticArchiver.py - Elastic Search Archival Tool
' Written by Lee Holder
'''

import os
import datetime
import time
import shutil
from elasticsearch import Elasticsearch
import tarfile
import smtplib
from email.mime.text import MIMEText

# These are the indices we're going to look for
arrIndexSearch = []
esHosts = []

strTarballPath = "/mnt/esSnap/tarball/"
strIndexArchPath = "/mnt/esSnap/snaps"

# Oldest index we want to keep online
intIdxAge = 400
# List of indexes we archived.
arrArchivedIdx = []

mailHost = ""
emailTo = ""

def elasticIndexsearch(strIndexSearch, fltPresent):
    intIdxAgeSec = intIdxAge * 86400
    dictIndices = objElastic.indices.get_alias(strIndexSearch + '-*')
    for strIdx in dictIndices:
        # print("Index: " + strIdx)
        arrIdx = strIdx.split('-')
        strIdxDotDate = arrIdx[2]
        # print(arrIdx[2])
        arrIdxDate = strIdxDotDate.split('.')
        strIdxDate = datetime.date(year=int(arrIdxDate[0]), day=int(arrIdxDate[2]), month=int(arrIdxDate[1]),)
        fltIdxEpocTime = time.mktime(strIdxDate.timetuple())
        fltMaxAge = fltPresent - intIdxAgeSec
        if fltIdxEpocTime < fltMaxAge:

            #print("Max Age  : " + str(fltMaxAge))
            #print("Index Age: " + str(fltIdxEpocTime))
            # This is an index to archive,
            arrArchivedIdx.append(strIdx)
            #print("Archive: " +strIdx)
    return arrArchivedIdx


def elasticArchive(arrArchive):
    '''
    :param arrArchive:
    :return: Nothing.
    Steps we're going to perform:
    1. Create the Elasticsearch snapshot repository
        curl -XPUT http://localhost:9200/_snapshot/log_archive -d ‘{ "type": "fs", "settings": { "location":"/mnt/esSnap/snaps", "compress":true}}’
    2. Snapshot the indices
        curl -XPUT http://localhost:9200/_snapshot/log_archive/logstash-2016.01.01?wait_for_completion=true -d '{ "indices":"logstash-2016.01.01", "ignore_unavailable":"true", "include_global_state": false }'
    3. Remove the indices
        curl -XDELETE http://localhost:9200/logstash-2016.01.01
    4. Go back to the main program (and then perform some stuff on the snapshots)
    '''

    try:
        #print("")
        # Create the repository:
        objElastic.snapshot.create_repository('log_archive',
                                              body={
                                                  "type": "fs",
                                                  "settings": {
                                                      "location": "/mnt/esSnap/snaps",
                                                      "compress": True
                                                  }
                                              })
    except Exception as e:
        msg = "ElasticSearch Repository Creation Failed! " + str(e)
        print(msg)
        sendEmailReportException(msg)
        exit(1)
    else:
        strIdx = ",".join(str(strArch) for strArch in arrArchive)
        #print(strIdx)
        try:
            strBody = "{\"indices\": \"" + strIdx + "\", \"ignore_unavailable\": \"true\", \"include_global_state\": \"false\"}"
            #print(strBody)
            strSnapName = "snapshot-" + str(fltPresent)
            #print(strSnapName)
            objElastic.snapshot.create('log_archive', strSnapName, body=strBody, wait_for_completion=False)
        except Exception as e:
            msg = "Create Repository operation for ElasticSearch Index Snapshot failed! " + str(e)
            print(msg)
            sendEmailReportException(msg)
            exit(1)
        else:
            # We need to ender a check loop to make sure the snapshots were successful, this will iterate every 5 seconds and make sure until it see a success
            while True:
                dictSnapStatus = objElastic.snapshot.status('log_archive', strSnapName)
                dictStatus = dictSnapStatus['snapshots']
                dictStatus = dictStatus[0]
                if dictStatus['state'] != "SUCCESS":
                    time.sleep(5)
                else:
                    break
            # Now we'll delete these indices
            try:
                #print(strIdx)
                objElastic.indices.delete(strIdx, request_timeout=60)
            except Exception as e:
                msg = "Failed deleting indexes: " + strIdx + " with error: " + str(e)
                print(msg)
                sendEmailReportException(msg)
                exit(1)


def createTarball():
    strTarFileName = strTarballPath + "elasticArchive-" + str(fltPresent) + ".tar.bz2"
    with tarfile.open(strTarFileName, "w:bz2") as tarball:
        tarball.add(strIndexArchPath, arcname=os.path.basename(strIndexArchPath))


def sendEmailReport(emailTo, ):
    msg = "Log Index archival completed for indexes older than " + str(intIdxAge) + " days\r\n The following Indices were archived: \r\n"
    for strIdx in arrArchivedIdx:
        msg = msg + "\t - " + strIdx + "\r\n"
    msg = MIMEText(msg)
    msg['Subject'] = "Elastic Search Archival complete"
    msg['From'] = 'noreply@example.com'
    msg['To'] = emailTo

    send = smtplib.SMTP(mailHost)
    send.send_message(msg)
    send.quit()


def sendEmailReportException(msg):
    msg = "There was a failure while archiving indices for Elastic Search: \r\n" + str(e)
    msg = msg + "\r\n Please investigate."
    msg = MIMEText(msg)
    msg['Subject'] = "Elastic Search Archival failure"
    msg['From'] = 'noreply@example.com'
    msg['To'] = emailTo

    send = smtplib.SMTP(mailHost)
    send.send_message(msg)
    send.quit()


if __name__ == "__main__":
    fltPresent = time.time()
    #print(fltPresent)
    objElastic = Elasticsearch(
        esHosts,
        sniff_on_start=True,
        sniff_on_connection_fail=True,
        sniffer_timeout=60
    )
    for strIndexSearch in arrIndexSearch:
        arrArchive = elasticIndexsearch(strIndexSearch, fltPresent)

    # Now we want to run the archival commands (Tested and working)
    elasticArchive(arrArchive)

    # remove the reference to the snapshot repository, this is kinda out of order, but, ehhhhh
    objElastic.snapshot.delete_repository('log_archive', request_timeout=60)

    # Ok, next part, we need to make that dump into a tarball so we can save some space, and possibly run it to tape.
    createTarball()

    # And now finally, delete the snapshots
    shutil.rmtree(strIndexArchPath + "/")
    os.mkdir(strIndexArchPath)

    # Finally, inform someone of what we've done
    sendEmailReport(emailTo)

