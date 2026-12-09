"""Serve the built site on localhost. The served folder is a link that each build switches,
so the path is resolved on every request. Folder listings are turned off.

Run: python3 -m overhang.serve PORT FOLDER
"""
import functools, http.server, os, sys


class Handler(http.server.SimpleHTTPRequestHandler):
    def list_directory(self, path):
        self.send_error(404, "Not found")
        return None

    def end_headers(self):
        self.send_header("Cache-Control", "public, max-age=300")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def main():
    port, folder = int(sys.argv[1]), os.path.expanduser(sys.argv[2])
    h = functools.partial(Handler, directory=folder)
    http.server.ThreadingHTTPServer(("127.0.0.1", port), h).serve_forever()


if __name__ == "__main__":
    main()
