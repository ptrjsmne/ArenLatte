# recommender.py
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class CoffeeRecommender:
    def __init__(self):
        self.df = None
        self.vectorizer = None
        self.tfidf_matrix = None
        self.cosine_sim = None

    def fit(self, df):
        """Melatih model: membangun matriks TF-IDF dan cosine similarity"""
        self.df = df.copy()

        # Gabungkan semua fitur menjadi satu kolom teks
        self.df['features'] = (
            self.df['origin'].astype(str) + ' ' +
            self.df['roast'].astype(str) + ' ' +
            self.df['tasting_notes'].astype(str) + ' ' +
            self.df.get('process', pd.Series([''] * len(self.df))).astype(str)
        )

        # Vektorisasi TF-IDF
        self.vectorizer = TfidfVectorizer(
            stop_words='english',
            max_features=5000,
            ngram_range=(1, 2)
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df['features'])

        # Hitung matriks cosine similarity
        self.cosine_sim = cosine_similarity(self.tfidf_matrix, self.tfidf_matrix)

        print(f"Model selesai dilatih, bentuk matriks similarity: {self.cosine_sim.shape}")
        return self

    def recommend_by_preference(self, user_query, top_n=5):
        """Rekomendasi kopi berdasarkan teks bebas dari user"""
        if self.vectorizer is None:
            raise ValueError("Panggil fit() terlebih dahulu untuk melatih model")

        # Ubah input user menjadi vektor
        user_vec = self.vectorizer.transform([user_query])

        # Hitung similarity dengan semua kopi
        scores = cosine_similarity(user_vec, self.tfidf_matrix)[0]

        # Urutkan dan ambil Top-N
        top_indices = scores.argsort()[-top_n:][::-1]

        results = self.df.iloc[top_indices].copy()
        results['similarity_score'] = [round(scores[i], 3) for i in top_indices]

        return results[['name', 'origin', 'roast', 'tasting_notes', 'similarity_score']]

    def recommend_similar_to(self, coffee_name, top_n=5):
        """Cari kopi lain yang paling mirip dengan kopi tertentu"""
        indices = self.df[self.df['name'].str.lower() == coffee_name.lower()].index
        if len(indices) == 0:
            # Pencocokan samar
            indices = self.df[self.df['name'].str.lower().str.contains(coffee_name.lower())].index

        if len(indices) == 0:
            return None

        idx = indices[0]
        sim_scores = list(enumerate(self.cosine_sim[idx]))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)[1:top_n+1]

        top_indices = [i[0] for i in sim_scores]
        results = self.df.iloc[top_indices].copy()
        results['similarity_score'] = [round(sim_scores[i][1], 3) for i in range(len(top_indices))]

        return results[['name', 'origin', 'roast', 'tasting_notes', 'similarity_score']]