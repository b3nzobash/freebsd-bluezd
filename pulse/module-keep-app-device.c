/*
 * module-keep-app-device: a program that opened a particular device itself
 * (e.g. Discord's input/output settings) stays on it when the default device
 * is changed.  Stock PulseAudio moves such a stream away if its device happened
 * to be the default.  Streams that asked for no device follow the default, and
 * moving a stream by hand (volume applet) works as before.
 *
 * SPDX-License-Identifier: LGPL-2.1-or-later
 */
#include <config.h>

#include <pulse/xmalloc.h>
#include <pulsecore/core.h>
#include <pulsecore/module.h>
#include <pulsecore/sink-input.h>
#include <pulsecore/source-output.h>

PA_MODULE_AUTHOR("Maksym Khutornyi");
PA_MODULE_DESCRIPTION("Keep streams on the device their application chose");
PA_MODULE_VERSION(PACKAGE_VERSION);
PA_MODULE_LOAD_ONCE(true);

struct userdata {
	pa_core *core;
	pa_defer_event *defer;
	pa_idxset *inputs, *outputs;	/* streams with a temporary preference */
};

/*
 * PulseAudio leaves streams alone whose preferred device is the old default.
 * The hook runs right before the streams are moved, so set the preference
 * there and take it back once that is over: a lasting one would be saved by
 * module-stream-restore as if the user had chosen it.
 */
static pa_hook_result_t
default_sink_cb(pa_core *c, pa_sink *def, struct userdata *u)
{
	pa_sink_input *i;
	uint32_t idx;

	PA_IDXSET_FOREACH(i, c->sink_inputs, idx) {
		if (!i->sink_requested_by_application || i->preferred_sink ||
		    !i->sink || i->sink == def)
			continue;
		i->preferred_sink = pa_xstrdup(i->sink->name);
		pa_idxset_put(u->inputs, i, NULL);
		c->mainloop->defer_enable(u->defer, 1);
	}
	return (PA_HOOK_OK);
}

static pa_hook_result_t
default_source_cb(pa_core *c, pa_source *def, struct userdata *u)
{
	pa_source_output *o;
	uint32_t idx;

	PA_IDXSET_FOREACH(o, c->source_outputs, idx) {
		if (!o->source_requested_by_application || o->preferred_source ||
		    !o->source || o->source == def)
			continue;
		o->preferred_source = pa_xstrdup(o->source->name);
		pa_idxset_put(u->outputs, o, NULL);
		c->mainloop->defer_enable(u->defer, 1);
	}
	return (PA_HOOK_OK);
}

static void
restore(struct userdata *u)
{
	pa_sink_input *i;
	pa_source_output *o;

	while ((i = pa_idxset_steal_first(u->inputs, NULL))) {
		pa_xfree(i->preferred_sink);
		i->preferred_sink = NULL;
	}
	while ((o = pa_idxset_steal_first(u->outputs, NULL))) {
		pa_xfree(o->preferred_source);
		o->preferred_source = NULL;
	}
}

static void
defer_cb(pa_mainloop_api *a, pa_defer_event *e, void *userdata)
{
	a->defer_enable(e, 0);
	restore(userdata);
}

/* moved by hand, or its device is gone: no longer the application's choice */
static pa_hook_result_t
input_moved_cb(pa_core *c, pa_sink_input *i, struct userdata *u)
{
	pa_idxset_remove_by_data(u->inputs, i, NULL);
	i->sink_requested_by_application = false;
	return (PA_HOOK_OK);
}

static pa_hook_result_t
output_moved_cb(pa_core *c, pa_source_output *o, struct userdata *u)
{
	pa_idxset_remove_by_data(u->outputs, o, NULL);
	o->source_requested_by_application = false;
	return (PA_HOOK_OK);
}

static pa_hook_result_t
input_unlink_cb(pa_core *c, pa_sink_input *i, struct userdata *u)
{
	pa_idxset_remove_by_data(u->inputs, i, NULL);
	return (PA_HOOK_OK);
}

static pa_hook_result_t
output_unlink_cb(pa_core *c, pa_source_output *o, struct userdata *u)
{
	pa_idxset_remove_by_data(u->outputs, o, NULL);
	return (PA_HOOK_OK);
}

#define	HOOK(h, cb)	pa_module_hook_connect(m, \
	&m->core->hooks[PA_CORE_HOOK_##h], PA_HOOK_NORMAL, (pa_hook_cb_t)cb, u)

int
pa__init(pa_module *m)
{
	struct userdata *u;

	m->userdata = u = pa_xnew0(struct userdata, 1);
	u->core = m->core;
	u->inputs = pa_idxset_new(NULL, NULL);
	u->outputs = pa_idxset_new(NULL, NULL);
	u->defer = m->core->mainloop->defer_new(m->core->mainloop, defer_cb, u);
	m->core->mainloop->defer_enable(u->defer, 0);

	HOOK(DEFAULT_SINK_CHANGED, default_sink_cb);
	HOOK(DEFAULT_SOURCE_CHANGED, default_source_cb);
	HOOK(SINK_INPUT_MOVE_FINISH, input_moved_cb);
	HOOK(SOURCE_OUTPUT_MOVE_FINISH, output_moved_cb);
	HOOK(SINK_INPUT_UNLINK, input_unlink_cb);
	HOOK(SOURCE_OUTPUT_UNLINK, output_unlink_cb);
	return (0);
}

void
pa__done(pa_module *m)
{
	struct userdata *u = m->userdata;

	if (!u)
		return;
	restore(u);
	m->core->mainloop->defer_free(u->defer);
	pa_idxset_free(u->inputs, NULL);
	pa_idxset_free(u->outputs, NULL);
	pa_xfree(u);
}
