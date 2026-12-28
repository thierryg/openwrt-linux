// SPDX-License-Identifier: GPL-2.0-only
/* hello-ubus: publish a "hello" object on ubus. */
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

#include <libubox/blobmsg_json.h>
#include <libubox/uloop.h>
#include <libubox/ulog.h>
#include <libubus.h>

static const char *greeting = "hello";
static unsigned int calls;
static struct blob_buf b;

enum { GREET_NAME, __GREET_MAX };

static const struct blobmsg_policy greet_policy[__GREET_MAX] = {
	[GREET_NAME] = { .name = "name", .type = BLOBMSG_TYPE_STRING },
};

static int hello_greet(struct ubus_context *ctx, struct ubus_object *obj,
		       struct ubus_request_data *req, const char *method,
		       struct blob_attr *msg)
{
	struct blob_attr *tb[__GREET_MAX];
	char text[128];

	(void)obj;
	(void)method;

	blobmsg_parse(greet_policy, __GREET_MAX, tb, blob_data(msg),
		      blob_len(msg));
	if (!tb[GREET_NAME])
		return UBUS_STATUS_INVALID_ARGUMENT;

	snprintf(text, sizeof(text), "%s, %s", greeting,
		 blobmsg_get_string(tb[GREET_NAME]));
	calls++;

	blob_buf_init(&b, 0);
	blobmsg_add_string(&b, "message", text);
	blobmsg_add_u32(&b, "calls", calls);
	return ubus_send_reply(ctx, req, b.head);
}

static int hello_status(struct ubus_context *ctx, struct ubus_object *obj,
			struct ubus_request_data *req, const char *method,
			struct blob_attr *msg)
{
	(void)obj;
	(void)method;
	(void)msg;

	blob_buf_init(&b, 0);
	blobmsg_add_string(&b, "greeting", greeting);
	blobmsg_add_u32(&b, "calls", calls);
	blobmsg_add_u32(&b, "uid", getuid());
	return ubus_send_reply(ctx, req, b.head);
}

static const struct ubus_method hello_methods[] = {
	UBUS_METHOD("greet", hello_greet, greet_policy),
	UBUS_METHOD_NOARG("status", hello_status),
};

static struct ubus_object_type hello_type =
	UBUS_OBJECT_TYPE("hello", hello_methods);

static struct ubus_object hello_object = {
	.name = "hello",
	.type = &hello_type,
	.methods = hello_methods,
	.n_methods = ARRAY_SIZE(hello_methods),
};

int main(int argc, char **argv)
{
	struct ubus_context *ctx;
	int opt, ret;

	while ((opt = getopt(argc, argv, "g:")) != -1) {
		if (opt != 'g') {
			fprintf(stderr, "usage: %s [-g greeting]\n", argv[0]);
			return EXIT_FAILURE;
		}
		greeting = optarg;
	}

	ulog_open(ULOG_SYSLOG, LOG_DAEMON, "hello-ubus");
	uloop_init();

	ctx = ubus_connect(NULL);
	if (!ctx) {
		ULOG_ERR("cannot connect to ubus\n");
		return EXIT_FAILURE;	/* procd respawns us */
	}
	ubus_add_uloop(ctx);

	ret = ubus_add_object(ctx, &hello_object);
	if (ret) {
		ULOG_ERR("cannot add object: %s\n", ubus_strerror(ret));
		ubus_free(ctx);
		return EXIT_FAILURE;
	}

	ULOG_INFO("ready, greeting '%s'\n", greeting);
	uloop_run();

	ubus_free(ctx);
	uloop_done();
	blob_buf_free(&b);
	return EXIT_SUCCESS;
}
