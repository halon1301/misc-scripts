#!/usr/bin/perl

#use Data::Dumper qw(Dumper);
use File::Copy;
use POSIX qw(strftime);
use Net::SMTP;
# Get the time the script started execution at
$startTime = localtime();

# Configurable Parameters
# Prod Params
# Dev params
$fromPl = '';
$archfromPl = '';
$errfromPl = '';
$outPath = '';
$logFile = '';
@mailReportTo = ('');
$mailFrom = 'noreply@example.com';
$mailHost = '';
$mailSubject = "[INFO] - Merge Report - $startTime";
$sendEmail = 1;

opendir(fromPl, $fromPl) or die ("Can't open fromPl Directory!!!" . $!);

# Global Date data
$dateHour = strftime "%Y%m%d-%H", localtime;
$hour = strftime "%H", localtime;
$date = strftime "%Y%m%d", localtime; # Used for file archival
# Logging stuff
$logFile = $logFile . "-" . $dateHour . ".log";
open(LOGFILE, ">", $logFile) or die ("Can't open log file!");
print LOGFILE "\n";
print LOGFILE "Starting Run for $startTime\n";
print LOGFILE "====================================================================\n";

# Start File processing
while ($reportFile = readdir(fromPl)) {
	next if ($reportFile =~ m/^\./);
	next if ($reportFile =~ m/Error/);
	next if ($reportFile =~ m/Archive/);
	next if ($reportFile =~ m/-out/);
	next if ($reportFile =~ m/Report/);
	next if ($reportFile =~ m/Return File/);
	# We should look for files from the previous Hour
	@arrReportFileSplit = split /\./, $reportFile;
	@arrReportFileSplitName = split /\_/, @arrReportFileSplit[0];
	if (substr(@arrReportFileSplitName[5], 0, 2) == ($hour - 1)) {
		if ($reportFile =~ m/ship/) {
			procShipment();
		} elsif ($reportFile =~/cancel/) {
			#procCancel();
		} else {
			print LOGFILE "[ERROR] Invalid/Unexpected file type :: Moved $reportFile to Error/ Directory\n";
			move("$reportFile", "$errfromPl");
		}
	}
}
closedir(fromPl);
$endTime = localtime();
print LOGFILE "[INFO] Run complete: $endTime\n";
print LOGFILE "\n This message is sent to: " . join(', ', @mailReportTo) . "\n";
close(LOGFILE);
if ($sendEmail) {
	sendEmail();
}

# Process the shipment File
sub procShipment() {
	my $i = 0;
	my $x = 0;
	print LOGFILE "[INFO] OriginalShipmentFile :: $fromPl$reportFile\n";
	# Open the shipment File
	open(INSHIPFILE, "<", $fromPl . $reportFile) or print LOGFILE ("[ERROR] Can't open the shipment file: $fromPl . $reportFile :: $!");
	#print Dumper \@arrOutFileName;
	# Build the filename for the Merged Output File, will have previous hour
	@arrReportFileSplitName[5] = $hour - 1 . "0000";
	$outFile = $outPath . join("_", @arrReportFileSplitName) . "-out.csv";
	#print LOGFILE "[INFO] CompiledShipFile :: " . $outFile . "\n";
	# Check if we need headers, if this file is empty, then add the headers.
	open(OUTSHIPFILE, "<", $outFile);
	$outFileFirst = <OUTSHIPFILE>;
	if ($outFileFirst eq "") {
		close(OUTSHIPFILE);
		open(OUTSHIPFILE, ">", $outFile);
		print LOGFILE "[INFO] CompiledShipFile :: New file, adding headers\n";
		print OUTSHIPFILE "Deliver By (mm/dd/yyyy), Product Code, Account Id, Last Name, First Name, Phone Number, Address 1, Address 2, City, State/Province, ZIP/Postal Code, Country, VIN, Vehicle Make, Vehicle Model, Vehicle Year, Shipped Date (mm/dd/yyyy), Courier, Tracking #, Device Serial Number, Delivered Date (mm/dd/yyyy)\n";
	}
	close(OUTSHIPFILE);
	open(OUTSHIPFILE, ">>", $outFile);
	while ($inRow = <INSHIPFILE>) {
		$i++;
		chomp($inRow);
		# Split it up, and start doing the manipulation for the outfiles, and the data
		@record = split /,/, $inRow;
		#print Dumper \@record;
		#print @record[1] . " ";
		#print @record[20] . "\n";
		# Check that we don't have the wrong number of columns
		if (@record[1] eq " Product Code") {
			# we have a header row
			print LOGFILE "[INFO] NOTICE :: File $reportFile has something that looks like a header row, first row skipped\n";
			next;
		} else {
			if (@record == 21) {
				# Record 18 is the tracking number, we need to cut the first 8 characters, and the last 4 off so it fits into the DS database
				@record[18] = substr(@record[18], 7);
				@record[18] = substr(@record[18], 0, 16);
				print OUTSHIPFILE join(",", @record) . "\n";
			} else {
				# We have a file that doesn't have the right number of columns
				print LOGFILE "[ERROR] Unexpected number of Columns at Line $i in file $reportFile :: Row has been skipped\n";
				$x++;
			}
		}
	}
	$procRows = $i - $x;
	print LOGFILE "[INFO] CompiledShipFile :: $reportFile updated $outFile with $procRows rows.\n";
	close(OUTSHIPFILE);
	close(INSHIPFILE);
	$inShipFile = $fromPl . $reportFile;
	checkArchLoc();
	$archLoc = $archfromPl . "/" . @arrReportFileSplitName[0] . "/" . $date;
	move("$inShipFile", "$archLoc");
}

# Process the Cancellation File
sub procCancel() {
	my $i = 0;
	my $x = 0;
	print LOGFILE "[INFO] OriginalCancellationFile :: $fromPl$reportFile\n";
	# Open the shipment File
	open(INCANCELFILE, "<", $fromPl . $reportFile) or print LOGFILE ("[ERROR] Can't open the cancellation file: $fromPl . $reportFile :: $!");
	#print Dumper \@arrOutFileName;
	# Build the filename for the Merged Output File, will have previous hour
	@arrReportFileSplitName[5] = $hour - 1 . "0000";
	$outFile = $outPath . join("_", @arrReportFileSplitName) . "-out.csv";
	#print LOGFILE "[INFO] CompiledShipFile :: " . $outFile . "\n";
	# Check if we need headers, if this file is empty, then add the headers.
	open(OUTCANCELFILE, "<", $outFile);
	$outFileFirst = <OUTCANCELFILE>;
	if ($outFileFirst eq "") {
		close(OUTCANCELFILE);
		open(OUTCANCELFILE, ">", $outFile);
		print LOGFILE "[INFO] CompiledCancelFile :: New file, adding headers\n";
		print OUTCANCELFILE "Deliver By (mm/dd/yyyy), Product Code, Account Id, Last Name, First Name, Phone Number, Address 1, Address 2, City, State/Province, ZIP/Postal Code, Country, VIN, Vehicle Make, Vehicle Model, Vehicle Year, Shipped Date (mm/dd/yyyy), Courier, Tracking #, Device Serial Number, Delivered Date (mm/dd/yyyy)\n";
	}
	close(OUTCANCELFILE);
	open(OUTCANCELFILE, ">>", $outFile);
	while ($inRow = <INCANCELFILE>) {
		$i++;
		chomp($inRow);
		# Split it up, and start doing the manipulation for the outfiles, and the data
		@record = split /,/, $inRow;
		# Check that we don't have the wrong number of columns
		if (@record == 21) {
			# Record 18 is the tracking number, we need to cut the first 8 characters, and the last 4 off so it fits into the DS database
			@record[18] = substr(@record[19], 6);
			@record[18] = substr(@record[19], 0, 16);
			print OUTCANCELFILE join(",", @record) . "\n";
		} else {
			# We have a file that doesn't have the right number of columns
			print LOGFILE "[ERROR] Unexpected number of Columns at Line $i in file $reportFile :: Row has been skipped\n";
			$x++;
		}
	}
	$procRows = $i - $x;
	print LOGFILE "[INFO] CompiledCancelFile :: $reportFile updated $outFile with $procRows rows.\n";
	close(OUTCANCELFILE);
	close(OUTCANCELFILE);
	$inShipFile = $fromPl . $reportFile;
	$archLoc = $archfromPl . "/" . @arrReportFileSplitName[0] . "/" . $date;
	#move("$inShipFile", "$archfromPl");
}

sub sendEmail() {
	foreach $mailTo (@mailReportTo) {
		$smtp = Net::SMTP->new($mailHost) or die "Can't connect to $mailHost :: $!";
		$smtp->mail($mailFrom);
		$smtp->to($mailTo);
		$smtp->data();
		$smtp->datasend("To: $mailTo\n");
		$smtp->datasend("From: $mailFrom\n");
		$smtp->datasend("Subject: $mailSubject\n");
		$smtp->datasend("\n");
		open(LOGFILE, "<", $logFile) or print "Augh!  Can't oopen LogFile! :: $!";
		while ($row = <LOGFILE>) {
			$smtp->datasend($row);
		}
		close(LOGFILE);
		$smtp->dataend();
		$smtp->quit();
	}
}

# check to make sure the archive location actually exists
sub checkArchLoc() {
	if (-d $archfromPl . "/" . @arrReportFileSplitName[0]) {
	} else {
		mkdir $archfromPl . "/" . @arrReportFileSplitName[0];
	}
	if (-d $archfromPl . "/" . @arrReportFileSplitName[0] . "/" . $date){
	} else {
		mkdir $archfromPl . "/" . @arrReportFileSplitName[0] . "/" . $date;
	}
}
