verifyBtn.MouseButton1Click:Connect(function()
    local enteredKey = keyBox.Text
    if enteredKey == "" then return end
    
    verifyBtn.Text = "Checking..."
    
    local url = FIREBASE_URL .. "/keys/" .. enteredKey .. ".json"
    local success, response = pcall(function() return httpGet(url) end)
    
    if success and response and response ~= "null" then
        local keyData = HttpService:JSONDecode(response)
        local currentTime = os.time()
        
        if keyData.expires and currentTime > keyData.expires then
            verifyBtn.Text = "Key Expired"
            task.wait(2)
            verifyBtn.Text = "Verify Key"
            return
        end
        
        local hwid_list = keyData.hwids or {}
        local max_dev = keyData.max_devices or 1
        local isAlreadyBound = false
        
        local playerName = LocalPlayer.Name
        local myEntry = playerName .. " (" .. hwid .. ")"
        
        for _, entry in ipairs(hwid_list) do
            -- Check kung kasama na yung hwid mo sa entry
            if type(entry) == "string" and string.find(entry, hwid) then
                isAlreadyBound = true
                break
            elseif type(entry) == "table" and entry.hwid == hwid then
                isAlreadyBound = true
                break
            end
        end
        
        if isAlreadyBound then
            isUnlocked = true
            verifyFrame.Visible = false
            mainFrame.Visible = true
            mainFrameVisible = true
            plFrame.Visible = showPlayerList
        else
            if #hwid_list >= max_dev then
                verifyBtn.Text = "Already Owned"
                task.wait(2)
                verifyBtn.Text = "Verify Key"
                return
            end
            
            -- I-save yung Username at HWID
            local newEntry = {username = playerName, hwid = hwid}
            table.insert(hwid_list, newEntry)
            
            local newData = HttpService:JSONEncode({hwids = hwid_list, max_devices = max_dev, expires = keyData.expires, generated_by = keyData.generated_by})
            local putSuccess = pcall(function() return httpPut(url, newData) end)
            
            if putSuccess then
                isUnlocked = true
                verifyFrame.Visible = false
                mainFrame.Visible = true
                mainFrameVisible = true
                plFrame.Visible = showPlayerList
            else
                verifyBtn.Text = "Error saving HWID"
                task.wait(2)
                verifyBtn.Text = "Verify Key"
            end
        end
    else
        verifyBtn.Text = "Invalid Key"
        task.wait(2)
        verifyBtn.Text = "Verify Key"
    end
end)
