import unittest
from links import reference

class LinkTests(unittest.TestCase):
    def test_platform_links(self):
        for url,service in [
            ("https://www.youtube.com/watch?v=nr7238qgtJM&list=RDnr7238qgtJM","youtube"),
            ("https://youtu.be/nr7238qgtJM","youtube"),
            ("https://music.youtube.com/watch?v=nr7238qgtJM","youtube_music"),
            ("https://open.spotify.com/track/0123456789012345678901","spotify"),
            ("https://www.deezer.com/fr/track/12345","deezer")]:
            result=reference(url)
            self.assertEqual(result["service"],service)
            self.assertEqual(result["audio_status"],"authorized_source_required")
    def test_reject_unsafe_and_playlist(self):
        for url in ["http://localhost/test","https://user@youtube.com/watch?v=nr7238qgtJM","https://youtube.com/playlist?list=x"]:
            with self.assertRaises(ValueError): reference(url)
    def test_direct(self):
        self.assertEqual(reference("https://example.org/song.wav")["service"],"direct")
