import { useState } from 'react';
import { useSettingsStore, usePeripheralStore } from '../../stores';
import { GlassCard } from '../ui';

function ToggleSwitch({ enabled, onChange, label, description }) {
  return (
    <div className="flex items-center justify-between py-4">
      <div>
        <h3 className="font-medium text-white">{label}</h3>
        {description && <p className="text-sm text-carbon-400 mt-1">{description}</p>}
      </div>
      <button
        onClick={() => onChange(!enabled)}
        className={`relative w-12 h-6 rounded-full transition-colors ${
          enabled ? 'bg-fizi-500' : 'bg-carbon-700'
        }`}
      >
        <span
          className={`absolute top-1 w-4 h-4 rounded-full bg-white transition-transform ${
            enabled ? 'left-7' : 'left-1'
          }`}
        />
      </button>
    </div>
  );
}

function SelectOption({ value, onChange, options, label, description }) {
  return (
    <div className="flex items-center justify-between py-4">
      <div>
        <h3 className="font-medium text-white">{label}</h3>
        {description && <p className="text-sm text-carbon-400 mt-1">{description}</p>}
      </div>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="px-3 py-2 bg-carbon-800 border border-carbon-700 rounded-lg text-sm text-white focus:outline-none focus:border-fizi-500"
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}

function SliderOption({ value, onChange, min, max, step, label, description, unit }) {
  return (
    <div className="py-4">
      <div className="flex items-center justify-between mb-2">
        <div>
          <h3 className="font-medium text-white">{label}</h3>
          {description && <p className="text-sm text-carbon-400 mt-1">{description}</p>}
        </div>
        <span className="text-fizi-400 font-mono">{value}{unit}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full h-2 bg-carbon-700 rounded-lg appearance-none cursor-pointer accent-fizi-500"
      />
    </div>
  );
}

function DeviceCard({ device, onDisconnect }) {
  const statusColors = {
    connected: 'bg-pulse-500',
    connecting: 'bg-flare-500 animate-pulse',
    disconnected: 'bg-carbon-600',
    error: 'bg-fizi-500',
  };
  
  return (
    <div className="flex items-center justify-between p-4 bg-carbon-800/50 rounded-lg">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-lg bg-carbon-700 flex items-center justify-center">
          {device.type === 'camera' && (
            <svg className="w-5 h-5 text-carbon-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
            </svg>
          )}
          {device.type === 'hrm' && (
            <svg className="w-5 h-5 text-fizi-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
            </svg>
          )}
          {device.type === 'vr' && (
            <svg className="w-5 h-5 text-volt-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} 
                d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
            </svg>
          )}
        </div>
        <div>
          <h4 className="font-medium text-white">{device.name}</h4>
          <div className="flex items-center gap-2 mt-1">
            <span className={`w-2 h-2 rounded-full ${statusColors[device.status]}`} />
            <span className="text-xs text-carbon-400 capitalize">{device.status}</span>
            {device.battery && (
              <span className="text-xs text-carbon-500">• {device.battery}%</span>
            )}
          </div>
        </div>
      </div>
      
      {device.status === 'connected' && (
        <button
          onClick={() => onDisconnect(device.id)}
          className="px-3 py-1 text-sm text-carbon-400 hover:text-fizi-400 transition-colors"
        >
          Disconnect
        </button>
      )}
    </div>
  );
}

export default function SettingsScreen() {
  const settings = useSettingsStore();
  const peripherals = usePeripheralStore();
  
  const [activeTab, setActiveTab] = useState('general');
  
  const tabs = [
    { id: 'general', label: 'General', icon: '⚙️' },
    { id: 'devices', label: 'Devices', icon: '📱' },
    { id: 'feedback', label: 'Feedback', icon: '🎯' },
    { id: 'display', label: 'Display', icon: '🖥️' },
    { id: 'data', label: 'Data & Privacy', icon: '🔒' },
  ];
  
  const mockDevices = [
    { id: 'cam-1', type: 'camera', name: 'Built-in Webcam', status: peripherals.camera.active ? 'connected' : 'disconnected' },
    { id: 'hrm-1', type: 'hrm', name: 'Polar H10', status: 'disconnected', battery: 85 },
  ];
  
  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-display font-bold text-white">Settings</h1>
        <p className="text-carbon-400 mt-1">Customize your FIZI experience</p>
      </div>
      
      <div className="flex gap-6">
        {/* Sidebar Tabs */}
        <div className="w-48 shrink-0">
          <nav className="space-y-1">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg text-left transition-colors ${
                  activeTab === tab.id
                    ? 'bg-fizi-500/10 text-fizi-400 border-l-2 border-fizi-500'
                    : 'text-carbon-400 hover:text-white hover:bg-carbon-800'
                }`}
              >
                <span>{tab.icon}</span>
                <span className="font-medium">{tab.label}</span>
              </button>
            ))}
          </nav>
        </div>
        
        {/* Content Area */}
        <div className="flex-1">
          {activeTab === 'general' && (
            <GlassCard className="p-6">
              <h2 className="text-lg font-semibold text-white mb-4">General Settings</h2>
              
              <div className="divide-y divide-carbon-800">
                <SelectOption
                  label="Theme"
                  description="Choose your preferred color scheme"
                  value={settings.theme}
                  onChange={settings.setTheme}
                  options={[
                    { value: 'dark', label: 'Dark (Default)' },
                    { value: 'light', label: 'Light' },
                    { value: 'system', label: 'System' },
                  ]}
                />
                
                <ToggleSwitch
                  label="Sound Effects"
                  description="Play sounds during workout feedback"
                  enabled={settings.soundEnabled}
                  onChange={settings.setSoundEnabled}
                />
                
                <SliderOption
                  label="Volume"
                  description="Adjust feedback volume"
                  value={Math.round(settings.volume * 100)}
                  onChange={(v) => settings.setVolume(v / 100)}
                  min={0}
                  max={100}
                  step={5}
                  unit="%"
                />
                
                <ToggleSwitch
                  label="Haptic Feedback"
                  description="Vibrate on rep completion (mobile/wearables)"
                  enabled={settings.hapticEnabled}
                  onChange={settings.setHapticEnabled}
                />
              </div>
            </GlassCard>
          )}
          
          {activeTab === 'devices' && (
            <div className="space-y-6">
              <GlassCard className="p-6">
                <div className="flex items-center justify-between mb-4">
                  <h2 className="text-lg font-semibold text-white">Connected Devices</h2>
                  <button className="px-4 py-2 bg-fizi-500 hover:bg-fizi-400 text-white text-sm font-medium rounded-lg transition-colors">
                    + Add Device
                  </button>
                </div>
                
                <div className="space-y-3">
                  {mockDevices.map((device) => (
                    <DeviceCard
                      key={device.id}
                      device={device}
                      onDisconnect={(id) => console.log('Disconnect:', id)}
                    />
                  ))}
                </div>
              </GlassCard>
              
              <GlassCard className="p-6">
                <h2 className="text-lg font-semibold text-white mb-4">Camera Settings</h2>
                
                <div className="divide-y divide-carbon-800">
                  <SelectOption
                    label="Camera Resolution"
                    description="Higher resolution improves tracking accuracy"
                    value="720p"
                    onChange={() => {}}
                    options={[
                      { value: '480p', label: '480p (Low)' },
                      { value: '720p', label: '720p (Recommended)' },
                      { value: '1080p', label: '1080p (High)' },
                    ]}
                  />
                  
                  <SliderOption
                    label="Frame Rate"
                    description="Target FPS for pose detection"
                    value={30}
                    onChange={() => {}}
                    min={15}
                    max={60}
                    step={5}
                    unit=" fps"
                  />
                  
                  <ToggleSwitch
                    label="Mirror Video"
                    description="Flip the camera feed horizontally"
                    enabled={true}
                    onChange={() => {}}
                  />
                </div>
              </GlassCard>
            </div>
          )}
          
          {activeTab === 'feedback' && (
            <GlassCard className="p-6">
              <h2 className="text-lg font-semibold text-white mb-4">Feedback Preferences</h2>
              
              <div className="divide-y divide-carbon-800">
                <SelectOption
                  label="Voice Coach"
                  description="AI voice for real-time feedback"
                  value="none"
                  onChange={() => {}}
                  options={[
                    { value: 'none', label: 'Disabled' },
                    { value: 'alex', label: 'Alex (Male)' },
                    { value: 'sam', label: 'Sam (Female)' },
                    { value: 'system', label: 'System Voice' },
                  ]}
                />
                
                <SelectOption
                  label="Feedback Frequency"
                  description="How often to provide form corrections"
                  value="normal"
                  onChange={() => {}}
                  options={[
                    { value: 'minimal', label: 'Minimal (Major issues only)' },
                    { value: 'normal', label: 'Normal (Recommended)' },
                    { value: 'detailed', label: 'Detailed (Every rep)' },
                  ]}
                />
                
                <ToggleSwitch
                  label="Rep Counter Audio"
                  description="Announce rep counts during exercise"
                  enabled={true}
                  onChange={() => {}}
                />
                
                <ToggleSwitch
                  label="Form Alerts"
                  description="Visual warnings for poor form"
                  enabled={true}
                  onChange={() => {}}
                />
                
                <SliderOption
                  label="Alert Sensitivity"
                  description="Threshold for form warnings"
                  value={70}
                  onChange={() => {}}
                  min={50}
                  max={90}
                  step={5}
                  unit="%"
                />
              </div>
            </GlassCard>
          )}
          
          {activeTab === 'display' && (
            <GlassCard className="p-6">
              <h2 className="text-lg font-semibold text-white mb-4">Display Options</h2>
              
              <div className="divide-y divide-carbon-800">
                <ToggleSwitch
                  label="Show Skeleton Overlay"
                  description="Display pose tracking visualization"
                  enabled={settings.overlayEnabled}
                  onChange={settings.setOverlayEnabled}
                />
                
                <ToggleSwitch
                  label="Show Rep Counter"
                  description="Large rep count display during workout"
                  enabled={true}
                  onChange={() => {}}
                />
                
                <ToggleSwitch
                  label="Show Timer"
                  description="Session duration timer"
                  enabled={true}
                  onChange={() => {}}
                />
                
                <ToggleSwitch
                  label="Show Heart Rate"
                  description="Display HR when device connected"
                  enabled={true}
                  onChange={() => {}}
                />
                
                <SelectOption
                  label="Metric Display"
                  description="Which metrics to show during workout"
                  value="detailed"
                  onChange={() => {}}
                  options={[
                    { value: 'minimal', label: 'Minimal' },
                    { value: 'standard', label: 'Standard' },
                    { value: 'detailed', label: 'Detailed' },
                  ]}
                />
              </div>
            </GlassCard>
          )}
          
          {activeTab === 'data' && (
            <div className="space-y-6">
              <GlassCard className="p-6">
                <h2 className="text-lg font-semibold text-white mb-4">Data Management</h2>
                
                <div className="divide-y divide-carbon-800">
                  <ToggleSwitch
                    label="Cloud Sync"
                    description="Sync workout data across devices"
                    enabled={true}
                    onChange={() => {}}
                  />
                  
                  <ToggleSwitch
                    label="Save Video Recordings"
                    description="Keep workout videos for review"
                    enabled={false}
                    onChange={() => {}}
                  />
                  
                  <div className="py-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <h3 className="font-medium text-white">Export Data</h3>
                        <p className="text-sm text-carbon-400 mt-1">Download your workout history</p>
                      </div>
                      <button className="px-4 py-2 bg-carbon-800 hover:bg-carbon-700 text-white text-sm font-medium rounded-lg transition-colors">
                        Export JSON
                      </button>
                    </div>
                  </div>
                </div>
              </GlassCard>
              
              <GlassCard className="p-6 border-fizi-500/30">
                <h2 className="text-lg font-semibold text-fizi-400 mb-4">Danger Zone</h2>
                
                <div className="space-y-4">
                  <div className="flex items-center justify-between p-4 bg-carbon-900 rounded-lg">
                    <div>
                      <h3 className="font-medium text-white">Reset Capability Profile</h3>
                      <p className="text-sm text-carbon-400 mt-1">Clear your baseline and start fresh</p>
                    </div>
                    <button className="px-4 py-2 border border-fizi-500 text-fizi-400 hover:bg-fizi-500 hover:text-white text-sm font-medium rounded-lg transition-colors">
                      Reset
                    </button>
                  </div>
                  
                  <div className="flex items-center justify-between p-4 bg-carbon-900 rounded-lg">
                    <div>
                      <h3 className="font-medium text-white">Delete All Data</h3>
                      <p className="text-sm text-carbon-400 mt-1">Permanently remove all workout history</p>
                    </div>
                    <button className="px-4 py-2 bg-fizi-500 hover:bg-fizi-400 text-white text-sm font-medium rounded-lg transition-colors">
                      Delete
                    </button>
                  </div>
                </div>
              </GlassCard>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
