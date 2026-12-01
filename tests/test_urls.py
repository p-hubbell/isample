from isample.urls import PostRef, extract_post_urls, non_post_instagram_urls, parse_post_url


def test_reel_with_tracking_query():
    assert extract_post_urls("check https://www.instagram.com/reel/C1abcDEF/?igsh=xyz") == [
        PostRef("https://www.instagram.com/reel/C1abcDEF/", "C1abcDEF")]


def test_post_and_reels_variants_and_dedupe():
    text = "instagram.com/p/AAA111/ https://instagram.com/reels/BBB222 https://www.instagram.com/p/AAA111/?img_index=2"
    assert [r.shortcode for r in extract_post_urls(text)] == ["AAA111", "BBB222"]


def test_audio_page_and_profile_are_not_posts():
    text = "https://www.instagram.com/reels/audio/123456/ https://www.instagram.com/someaccount/"
    assert extract_post_urls(text) == []
    assert len(non_post_instagram_urls(text)) == 2


def test_share_links():
    text = "https://www.instagram.com/share/Ab12Cd34E and instagram.com/share/reel/BxYz12/?igsh=q"
    assert extract_post_urls(text) == [
        PostRef("https://www.instagram.com/share/Ab12Cd34E/", "Ab12Cd34E", "share"),
        PostRef("https://www.instagram.com/share/BxYz12/", "BxYz12", "share")]
    assert non_post_instagram_urls(text) == []


def test_parse_resolved_url():
    assert parse_post_url("https://www.instagram.com/p/DGdX9l6s7rZ/?dmpr=x&utm_source=ig_web_copy_link") == \
        PostRef("https://www.instagram.com/p/DGdX9l6s7rZ/", "DGdX9l6s7rZ")
    assert parse_post_url("https://www.instagram.com/someaccount/") is None


def test_username_prefixed_post_and_trailing_punctuation():
    text = "(see https://www.instagram.com/someacct/reel/C9xyZ_1/?igsh=a), notinstagram.com/p/NOPE1/"
    assert extract_post_urls(text) == [PostRef("https://www.instagram.com/reel/C9xyZ_1/", "C9xyZ_1")]


def test_non_instagram_ignored():
    assert extract_post_urls("https://youtube.com/watch?v=x") == []
    assert non_post_instagram_urls("https://youtube.com/watch?v=x") == []
