ALTER TABLE pricematch.favorites
ADD CONSTRAINT favorites_user_fkey
FOREIGN KEY (user_id)
REFERENCES public.users(id)
ON DELETE CASCADE;

ALTER TABLE pricematch.price_alerts
ADD CONSTRAINT price_alerts_user_fkey
FOREIGN KEY (user_id)
REFERENCES public.users(id)
ON DELETE CASCADE;

ALTER TABLE pricematch.match_reviews
ADD CONSTRAINT match_reviews_user_fkey
FOREIGN KEY (reviewed_by)
REFERENCES public.users(id)
ON DELETE SET NULL;

CREATE INDEX match_reviews_reviewed_by_idx
ON pricematch.match_reviews(reviewed_by);
