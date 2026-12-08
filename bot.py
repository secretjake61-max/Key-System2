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
            verifyBtn.Text = "Key Expired!"
            task.wait(2)
            verifyBtn.Text = "Verify Key"
            return
        end
        
        local hwid_list = keyData.hwids or {}
        local max_dev = keyData.max_devices or 1
        local isAlreadyBound = false
        
        for _, id in ipairs(hwid_list) do
            if id == hwid then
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
                verifyBtn.Text = "Max devices reached!"
                task.wait(2)
                verifyBtn.Text = "Verify Key"
                return
            end
            
            -- Bind new HWID
            table.insert(hwid_list, hwid)
            local newData = HttpService:JSONEncode({hwids = hwid_list, max_devices = max_dev, expires = keyData.expires})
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
