property pythonBin : "/Users/joseph_anderson/.pyenv/shims/python" -- Change to e.g. "/Users/you/venv/bin/python" if using a venv
property pythonScript : "/Users/joseph_anderson/Library/Scripts/bin/c1-autocrop.py"
property tempRecipeName : "autocrop-temp"
set tempDir to (do shell script "mktemp -d -t copystand_co.XXXXXX")

tell application "Capture One"
	if not (exists current document) then return
	set selectedVariants to selected variants
	set totalCount to (count of selectedVariants)
	if totalCount is 0 then
		display notification "Select at least one image first." with title "Contour Crop"
		return
	end if

	repeat
		set userInput to text returned of (display dialog "Crop Margin (0-100%)" default answer "2")
		try
			set cropMarginPercentage to userInput as integer
			if cropMarginPercentage >= 0 and cropMarginPercentage <= 100 then
				set cropMargin to cropMarginPercentage / 100
				exit repeat
			else
				display alert "Out of Range" message "Please enter a number between 0 and 100."
			end if
		on error
			display alert "Invalid Input" message "Please enter a valid whole number between 0 and 100."
		end try
	end repeat

	-- Create temporary JPEG export recipe
	tell current document
		-- Save the current recipe first
		set originalRecipeName to ""
		try
			set originalRecipe to current recipe
			-- Accessing 'name' or checking 'exists' inside try catches the deleted reference
			if exists originalRecipe then
				set originalRecipeName to name of originalRecipe
			end if
		end try
		try
			set tempRecipe to recipe named tempRecipeName
		on error
			set tempRecipe to make new recipe with properties {name:tempRecipeName, enabled:false, root folder type:custom location, root folder location:tempDir}
		end try
		tell tempRecipe
			set output format to JPEG
			set JPEG quality to 70
			set root folder type to custom location
			set root folder location to tempDir
			set scaling method to Long_Edge
			set scaling unit to pixels
			set primary scaling value to 2000
			set sharpening to no output sharpening
		end tell
	end tell

	-- Initialize Capture One's native progress bar
	set progress total units to totalCount
	set progress completed units to 0
	set progress text to "Auto-Cropping"
	set progress additional text to "Beginning to process..."
	
	set i to 1
	
	repeat with aVariant in selectedVariants
		-- Prepare clean temp directory
		do shell script "rm -f " & quoted form of tempDir & "/*.jpg " & quoted form of tempDir & "/*.jpeg"
		
		tell aVariant to set imgName to name of parent image
		
		set progress additional text to "Processing " & i & " of " & totalCount & ": " & imgName
		
		-- Reset existing crop/rotation so OpenCV sees the full uncropped frame
		tell aVariant
			set rotation of adjustments to 0
			maximum crop
			set {maxCX, maxCY, fullW, fullH} to crop
			set crop aspect ratio to "Unconstrained"
		end tell
		
		-- Export temporary JPEG
		process aVariant recipe tempRecipeName
		
		-- Wait for Capture One's background queue to finish writing the JPEG
		set exportedFile to my waitForExportedJPEG(tempDir, 30)
		
		if exportedFile is not "" then
			try
				set pyCmd to quoted form of pythonBin & " " & quoted form of pythonScript & " --image-path " & quoted form of exportedFile & " --margin " & cropMargin
				set pyOutput to do shell script pyCmd
				
				-- display dialog pyOutput
				
				-- Parse "normCX,normCY,normW,normH,rotAngle"
				set AppleScript's text item delimiters to ","
				set vals to text items of pyOutput
				set AppleScript's text item delimiters to ""
				
				set normCX to (item 1 of vals) as real
				set normCY to (item 2 of vals) as real
				set normW to (item 3 of vals) as real
				set normH to (item 4 of vals) as real
				set rotAngle to (item 5 of vals) as real
				
				-- display dialog rotAngle
				
				-- Map normalized coordinates back to full variant pixel dimensions
				tell aVariant
					
					
					set cropCX to round (maxCX + (normCX - 0.5) * fullW)
					set cropCY to round (maxCY - (normCY - 0.5) * fullH)
					set cropW to round (normW * fullW)
					set cropH to round (normH * fullH)
					
					-- Capture One crop expects {centerX, centerY, width, height} in pixels
					set crop to {cropCX, cropCY, cropW, cropH}
					set rotation of adjustments to rotAngle
				end tell
			on error errMsg
				display notification errMsg with title "Contour Crop Error"
			end try
		end if
		set progress completed units to i
		set i to i + 1
	end repeat
	
	-- Clean up temporary recipe and temp folder
	set progress total units to 0
	tell current document
		if exists recipe originalRecipeName then
			set current recipe to recipe originalRecipeName
		else
			-- Fallback:
			tell tempRecipe
				set output format to Tiff
				set scaling method to Fixed
				set primary scaling value to 100
			end tell
		end if
		try
			delete recipe named tempRecipeName
		end try
	end tell
	do shell script "rm -rf " & quoted form of tempDir
end tell

on waitForExportedJPEG(folderPath, timeoutSeconds)
	set maxAttempts to timeoutSeconds * 5
	repeat maxAttempts times
		set foundFile to do shell script "find " & quoted form of folderPath & " -maxdepth 1 -type f \\( -iname '*.jpg' -o -iname '*.jpeg' \\) | head -n 1"
		if foundFile is not "" then
			-- Verify file size is non-zero and has finished flushing to disk
			set size1 to (do shell script "stat -f%z " & quoted form of foundFile) as integer
			delay 0.05
			set size2 to (do shell script "stat -f%z " & quoted form of foundFile) as integer
			if size2 > 0 and size1 = size2 then
				return foundFile
			end if
		end if
		delay 0.05
	end repeat
	return ""
end waitForExportedJPEG