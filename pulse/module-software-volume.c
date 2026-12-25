/*
 * module-software-volume: give OSS devices the volume control every other
 * PulseAudio device has.  module-oss writes the percentage to both the "vol"
 * and the "pcm" control of the sound card; each of them counts in decibels, so
 * together 50% is next to silence, and more than 100% is impossible.  This
 * leaves the card at 100% and lets PulseAudio scale the samples.
 *
 * SPDX-License-Identifier: LGPL-2.1-or-later
 */
#include <config.h>

#include <string.h>

#include <pulse/volume.h>
#include <pulse/xmalloc.h>
#include <pulsecore/core.h>
#include <pulsecore/log.h>
#include <pulsecore/module.h>
#include <pulsecore/sink.h>
#include <pulsecore/source.h>

PA_MODULE_AUTHOR("Maksym Khutornyi");
PA_MODULE_DESCRIPTION("Software volume for OSS devices");
PA_MODULE_VERSION(PACKAGE_VERSION);
PA_MODULE_LOAD_ONCE(true);

static bool
is_oss(const char *driver)
{
	return (driver != NULL && strstr(driver, "module-oss") != NULL);
}

static pa_hook_result_t
sink_cb(pa_core *c, pa_sink *s, void *u)
{
	pa_cvolume was, full;

	if (!is_oss(s->driver) || !(s->flags & PA_SINK_HW_VOLUME_CTRL))
		return (PA_HOOK_OK);
	was = *pa_sink_get_volume(s, false);
	pa_cvolume_reset(&full, s->sample_spec.channels);
	pa_sink_set_volume(s, &full, true, false);	/* the card */
	pa_sink_set_get_volume_callback(s, NULL);
	pa_sink_set_set_volume_callback(s, NULL);
	pa_sink_set_volume(s, &was, true, s->save_volume);
	pa_log_info("%s: software volume", s->name);
	return (PA_HOOK_OK);
}

static pa_hook_result_t
source_cb(pa_core *c, pa_source *s, void *u)
{
	pa_cvolume was, full;

	if (!is_oss(s->driver) || !(s->flags & PA_SOURCE_HW_VOLUME_CTRL))
		return (PA_HOOK_OK);
	was = *pa_source_get_volume(s, false);
	pa_cvolume_reset(&full, s->sample_spec.channels);
	pa_source_set_volume(s, &full, true, false);
	pa_source_set_get_volume_callback(s, NULL);
	pa_source_set_set_volume_callback(s, NULL);
	pa_source_set_volume(s, &was, true, s->save_volume);
	pa_log_info("%s: software volume", s->name);
	return (PA_HOOK_OK);
}

int
pa__init(pa_module *m)
{
	pa_sink *s;
	pa_source *o;
	uint32_t idx;

	PA_IDXSET_FOREACH(s, m->core->sinks, idx)
		sink_cb(m->core, s, NULL);
	PA_IDXSET_FOREACH(o, m->core->sources, idx)
		source_cb(m->core, o, NULL);
	pa_module_hook_connect(m, &m->core->hooks[PA_CORE_HOOK_SINK_PUT],
	    PA_HOOK_LATE, (pa_hook_cb_t)sink_cb, NULL);
	pa_module_hook_connect(m, &m->core->hooks[PA_CORE_HOOK_SOURCE_PUT],
	    PA_HOOK_LATE, (pa_hook_cb_t)source_cb, NULL);
	return (0);
}
