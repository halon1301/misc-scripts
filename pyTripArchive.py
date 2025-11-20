#!/usr/bin/python3

'''
' pyTripArchive.py - A threaded Trip Archival tool.
'''

import os
import datetime
import sys
import platform
import time
import shutil
import smtplib
from email.mime.text import MIMEText
from concurrent.futures.thread import ThreadPoolExecutor


# Dynamic variables:
systemName = platform.node()
today = datetime.datetime.now()
pid = os.getpid()

# Static Configuration Variables
# The location of ingested trips
tripPath = "/opt/ingestion/ok/"
# The oldest trips we want to archive (in days)
tripAge = 90
archDir = "/mnt/archive"
archPath = archDir + "/" + systemName + "/TESTstart-" + str(today.date()) + "/"
startMarkFile = archDir + "/" + systemName + "/started-" + str(today.date()) + "-startedTEST"
completeFile = archDir + "/" + systemName + "/started-" + str(today.date()) + "-completedTEST"

LOCKFILE = "/var/lock/TESTpyArchive.lock"

mailHost = ""
emailTo = ""
sendEmail = True
dbgOn = False

# Static Variables
moverThreads = 4 #DON'T CHANGE THIS, we need to manually edit the threadPool otherwise

# Initializations
threadOffset = 0

if dbgOn:
    # Print out basic debugging variables
    print("Hostname: " + systemName)
    print("Archival Path: " + archPath)
    print("Complete File: " + completeFile)
# Lock/check lock
if not dbgOn:
    if os.path.isfile(LOCKFILE):
        print("LOCKFILE: " + LOCKFILE + " Exists")
        quit()
    else:
        lockFile = open(LOCKFILE, "w")
        lockFile.write(str(pid))
        lockFile.close()

'''
Lets start looking for files!
'''


def getFileList(tripAge, tripPath):
    tripAgeSec = tripAge * 86400
    present = time.time()
    for root, dir, files in os.walk(tripPath, topdown=False):
        for file_ in files:
            #subDirPath = os.path.join(root, name)
            subDirFile = os.path.join(root, file_)
            if (present - os.path.getmtime(subDirFile)) > tripAgeSec:
                yield subDirFile


def checkArchLocations(archDir, archPath):
    # First check the mount point
    if not os.path.isdir(archDir):
        print("Archive Directory: " + archDir + " does not exist!")
        quit()
    # Then, check the path
    elif not os.path.ismount(archDir):
        print("Archive Directory is not mounted!")
        quit()
    elif not os.path.isdir(archPath):
        # Well, this is only a half problem, lets create it
        os.makedirs(archPath)
        if not os.path.isdir(archPath):
            print("Full Archive Path: " + archPath + " does not exist!")
            quit()
    elif not os.access(startMarkFile, os.W_OK):
        print("Unable to write start Marker the archive Path!")
        quit()


def isListThreadSafe(fileListLen, moverThreads, threadOffset):
    while fileListLen % moverThreads != 0:
        fileListLen = fileListLen - 1
        threadOffset = threadOffset + 1
    return threadOffset


def fileMover(filesForThread, filesStart, fileList, archPath):
    if dbgOn:
        print("File Index this thread will Start at: " + str(filesStart))
        print("Max File Index this thread will process: " + str(filesForThread))

    for i in range(filesStart, filesForThread):
        curFile = fileList[i]
        archPath = buildDirStructure(curFile, archPath)
        if dbgOn:
            print("Moving file: " + curFile)
        # if not dbgOn:
        try:
            shutil.copy(curFile, archPath)
        except:
            print("Unable to copy file")
        else:
            #print("Copy Successful.")
            os.remove(curFile)


def buildDirStructure(curFile, archPath):
    arrTripFilePathName = curFile.split('/')
    intTripFileLen = len(arrTripFilePathName)
    strTripFileName = arrTripFilePathName[intTripFileLen - 1]
    arrTripFileName = strTripFileName.split('_')

    if len(arrTripFileName[0]) > 15:  # This is not an IMEI, it's an Apple UUID
        strDevId = arrTripFileName[0]
        strTripFileNameR = arrTripFileName[1]
        strTripFileDate = strTripFileNameR[0:8]
        strSub1 = strDevId[0:3]
        strSub2 = strDevId[3:6]
        if dbgOn:
            print('UUID\n')
            print("sub1  " + strSub1)
            print("sub2   " + strSub2)
            print("uuid " + strDevId)
            print("date " + strTripFileDate)
    else:
        strDevId = arrTripFileName[0]
        strTripFileNameR = arrTripFileName[1]
        strTripFileDate = strTripFileNameR[0:8]

        # Break the IMEI down in to it's parts
        strSub1 = strDevId[0:8]
        strSub2 = strDevId[8:11]
        if dbgOn:
            print('IMEI\n')
            print("tac  " + strSub1)
            print("sn   " + strSub2)
            print("imei " + strDevId)
            print("date " + strTripFileDate)

    checkDirStructure(archPath, strSub1, strSub2, strDevId, strTripFileDate)
    return archPath


def checkDirStructure(archPath, strSub1, strSub2, strDevId, strTripFileDate):
    archPath = archPath + "/" + strSub1
    if not os.path.isdir(archPath):
        os.makedirs(archPath)
        if not os.path.isdir(archPath):
            print("Full Archive Path: " + archPath + " does not exist!")
            quit()
    archPath = archPath + "/" + strSub2
    if not os.path.isdir(archPath):
        os.makedirs(archPath)
        if not os.path.isdir(archPath):
            print("Full Archive Path: " + archPath + " does not exist!")
            quit()
    archPath = archPath + "/" + strDevId
    if not os.path.isdir(archPath):
        os.makedirs(archPath)
        if not os.path.isdir(archPath):
            print("Full Archive Path: " + archPath + " does not exist!")
            quit()
    archPath = archPath + "/" + strTripFileDate
    if not os.path.isdir(archPath):
        os.makedirs(archPath)
        if not os.path.isdir(archPath):
            print("Full Archive Path: " + archPath + " does not exist!")
            quit()

    return archPath


def sendEmailReport(emailTo, systemName):
    msg = MIMEText("This archival run for " + systemName + " started on: " + str(today.date()) + " has archived " + str(fileListLen) + " across 4 threads.")
    msg['Subject'] = "Archival Completed for " + systemName + " started on " + str(today.date())
    msg['From'] = 'noreply@example.com'
    msg['To'] = emailTo

    send = smtplib.SMTP(mailHost)
    send.send_message(msg)
    send.quit()


if __name__ == "__main__":
    fileList = list(getFileList(tripAge, tripPath))

    fileListLen = len(fileList)
    '''
     Check that the list of files splits between the threads, if not, how much do we have to drop to a random thread
     With the thread offset, we'll just give the last thread all of the offset files, it's hacky, but it works
     this does require the thread to know what thread it is, but we can do that inside of the fileMover def
    '''
    threadOffset = isListThreadSafe(fileListLen, moverThreads, threadOffset)
    appendLen = fileListLen + threadOffset

    filesPerThread = int(fileListLen / 4)

    # Build the numbers for the

    if dbgOn:
        print("Length of File List: " + str(len(fileList)))
        print("Threads: " + str(moverThreads))
        print("Thread Offset: " + str(threadOffset))
        print("Files Per thread: " + str(filesPerThread))

    filesForThread0 = filesPerThread
    filesForThread1 = filesForThread0 + filesPerThread
    filesForThread2 = filesForThread1 + filesPerThread
    filesForThread3 = filesForThread2 + filesPerThread + threadOffset

    if dbgOn:
        print("Length of File List: " + str(len(fileList)))
        print("Threads: " + str(moverThreads))
        print("Thread Offset: " + str(threadOffset))
        print("Files Per thread: " + str(filesPerThread))
        print("Files Per thread0: " + str(filesForThread0))
        print("Files Per thread1: " + str(filesForThread1))
        print("Files Per thread2: " + str(filesForThread2))
        print("Files Per thread3: " + str(filesForThread3))
    '''
    ' Before we start moving, lets make sure our archival directories exist, if they don't
    ' lets bail, because we can't actually run
    '''

    startMark = open(startMarkFile, "w")
    startMark.write("Started")
    startMark.close()
    checkArchLocations(archDir, archPath)


    with ThreadPoolExecutor(max_workers=4) as executor:
        filesStart = 0
        filesForThread = filesPerThread
        executor.submit(fileMover(filesForThread, filesStart, fileList, archPath))
        filesStart = filesForThread + 1
        filesForThread = filesForThread + filesPerThread
        executor.submit(fileMover(filesForThread, filesStart, fileList, archPath))
        filesStart = filesForThread + 1
        filesForThread = filesForThread + filesPerThread
        executor.submit(fileMover(filesForThread, filesStart, fileList, archPath))
        filesStart = filesForThread + 1
        filesForThread = filesForThread + filesPerThread + threadOffset
        executor.submit(fileMover(filesForThread, filesStart, fileList, archPath))

    # Send out the completion email
    if sendEmail:
        sendEmailReport(emailTo, systemName)

    # Write out the Complete file
    if not dbgOn:
        complete = open(completeFile, "w")
        complete.write("Completed")
        complete.close()

    #Remove the lockfile
    if not dbgOn:
        os.remove(LOCKFILE)
