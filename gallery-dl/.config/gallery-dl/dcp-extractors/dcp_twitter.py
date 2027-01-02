"""Expose X's inline English translation to the current-post text writer."""

import html

from gallery_dl.extractor.twitter import TwitterTweetExtractor


class TranslatedTweetExtractor(TwitterTweetExtractor):
    def _transform_tweet(self, tweet):
        metadata = super()._transform_tweet(tweet)
        inline = tweet.get("grok_translated_post_with_availability")
        if not isinstance(inline, dict) or inline.get("is_available") is False:
            return metadata
        data = inline.get("data")
        if isinstance(data, dict):
            target = data.get("destination_language")
            text = data.get("translation")
            if (isinstance(target, str) and target.lower().partition("-")[0] == "en"
                    and isinstance(text, str) and text.strip()):
                metadata["dcp_english"] = html.unescape(text.strip())
        return metadata
