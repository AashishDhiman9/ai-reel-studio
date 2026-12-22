param(
    [Parameter(Mandatory = $true)][string]$TextPath,
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [Parameter(Mandatory = $true)][string]$Language,
    [string]$VoiceName = "Auto"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$synthesizer = New-Object System.Speech.Synthesis.SpeechSynthesizer

try {
    $culturePrefix = switch -Regex ($Language) {
        "^(?i)Hindi" { "hi"; break }
        "^(?i)English|Hinglish" { "en"; break }
        default { "" }
    }

    $selectedPreferredVoice = $false
    if ($VoiceName -and $VoiceName -ne "Auto") {
        $namedVoice = $synthesizer.GetInstalledVoices() |
            Where-Object { $_.Enabled -and $_.VoiceInfo.Name -eq $VoiceName } |
            Select-Object -First 1
        if ($namedVoice) {
            $synthesizer.SelectVoice($namedVoice.VoiceInfo.Name)
            $selectedPreferredVoice = $true
        }
    }

    if (-not $selectedPreferredVoice -and $culturePrefix) {
        $matchingVoice = $synthesizer.GetInstalledVoices() |
            Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name.StartsWith($culturePrefix, [StringComparison]::OrdinalIgnoreCase) } |
            Select-Object -First 1
        if ($matchingVoice) {
            $synthesizer.SelectVoice($matchingVoice.VoiceInfo.Name)
        }
    }

    $synthesizer.Rate = 0
    $synthesizer.Volume = 100
    $synthesizer.SetOutputToWaveFile($OutputPath)
    $text = [System.IO.File]::ReadAllText($TextPath, [System.Text.Encoding]::UTF8)
    $synthesizer.Speak($text)
    $synthesizer.SetOutputToNull()
    Write-Output ("VOICE=" + $synthesizer.Voice.Name + " (" + $synthesizer.Voice.Culture.Name + ")")
}
finally {
    $synthesizer.Dispose()
}
