-- Only invoked for a new, private session owned by this setup run.
local s = load_session(arg[1], 'Calibration')
assert(s, 'No se pudo cargar la sesión')
local refs = {'Click 1', 'Exercise_Reference'}
local tracks = {'Click', 'Exercise_Reference', 'Bajo_Quinto'}
if arg[3] == 'guided' then
    table.insert(refs, 'Guide')
    table.insert(tracks, 'Guide')
end
if arg[2] == 'create' then
    for _, name in ipairs(tracks) do
        s:new_audio_track(1, 2, ARDOUR.RouteGroup(), 1, name, -1, ARDOUR.TrackMode.Normal, true)
    end
    local track = s:route_by_name('Bajo_Quinto'):to_track()
    track:set_meter_point(ARDOUR.MeterPoint.MeterInput, false)
    track:monitoring_control():set_value(ARDOUR.MonitorChoice.MonitorDisk, PBD.GroupControlDisposition.NoGroup)
    ARDOUR.LuaAPI.usleep(200000)
else
    for _, name in ipairs(refs) do
        local regions = s:route_by_name(name):to_track():playlist():region_list()
        assert(regions:size() == 1, 'Referencia ambigua')
        for region in regions:iter() do
            local frames = region:to_audioregion():audio_source(0):readable_length()
            assert(frames > 0, 'Referencia vacía')
            region:set_position(Temporal.timepos_t(0))
            region:set_length(Temporal.timecnt_t(frames))
            assert(region:position():samples() == 0)
            assert(region:length():samples() == frames)
            s:set_session_extents(Temporal.timepos_t(0), Temporal.timepos_t(frames))
        end
    end
end
s:save_state('')
print('LEARNING_SESSION_OK')
close_session()
quit()
